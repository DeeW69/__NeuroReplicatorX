from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List

from ..config import DEFAULT_OUTPUT_DIR, DEFAULT_REFERENCE_SPECIES
from ..core import consensus, verdicts
from ..data_sources import geo_loader, geo_search
from ..pipelines import clustering, clustering_real, cross_species, qc, signatures
from ..pipelines import real_data
from ..reporting import templates
from ..reporting.export import write_report_md
from ..utils.files import ensure_dir, write_json
from .discovery_profile import DiscoveryProfile
from .study_profile import StudyProfile


@dataclass
class RunResult:
    run_id: str
    run_dir: Path
    report_path: Path
    metrics_path: Path


class Runner:
    """Coordinates execution of replicate/discover workflows."""

    NON_NEURONAL_SIGNATURES = {"astrocyte", "oligodendrocyte", "microglia"}

    def __init__(self) -> None:
        self.logger = logging.getLogger(self.__class__.__name__)

    def _prepare_run_dir(self, out_root: Path, run_id: str) -> Path:
        run_dir = ensure_dir(Path(out_root) / run_id)
        self.logger.debug("Run directory prepared at %s", run_dir)
        return run_dir

    def run_replicate(self, study_dir: Path, out_root: Path | None, run_id: str) -> RunResult:
        out_root = Path(out_root or DEFAULT_OUTPUT_DIR)
        run_dir = self._prepare_run_dir(out_root, run_id)
        profile = StudyProfile.from_directory(Path(study_dir))
        self.logger.info("Replicating study %s", profile.id)

        data_state = {
            "datasets": profile.datasets,
            "regions": profile.regions,
            "species": profile.species_source,
        }

        qc_data, qc_metrics = qc.run_qc(data_state)
        cluster_data, cluster_metrics = clustering.run_clustering(qc_data)
        signature_scores, signature_metrics = signatures.score_signatures(cluster_data, profile.marker_sets)

        all_marker_genes = sorted({gene for genes in profile.marker_sets.values() for gene in genes})
        ortholog_mapping, cross_metrics = cross_species.map_orthologs(
            profile.species_source,
            DEFAULT_REFERENCE_SPECIES,
            all_marker_genes,
        )

        metrics = {
            "mode": "replicate",
            "study_id": profile.id,
            "run_id": run_id,
            "qc": qc_metrics,
            "clustering": cluster_metrics,
            "signatures": signature_metrics,
            "cross_species": cross_metrics,
        }

        sections = [
            templates.summary_section(profile.title, "replicate", run_id),
            templates.data_section(profile, ortholog_mapping),
            templates.qc_section(qc_metrics),
            templates.clustering_section(cluster_metrics, cluster_data.get("clusters", [])),
            templates.signatures_section(signature_scores, signature_metrics),
            templates.conclusion_section("Replication stub completed successfully."),
        ]

        report_path = write_report_md(run_dir, sections)
        metrics_path = run_dir / "metrics.json"
        write_json(metrics_path, metrics)
        self.logger.info("Replication outputs stored in %s", run_dir)
        return RunResult(run_id=run_id, run_dir=run_dir, report_path=report_path, metrics_path=metrics_path)

    def run_discover(
        self,
        profile_path: Path,
        out_root: Path | None,
        run_id: str,
        *,
        neuronal_only: bool = False,
        geo_search: bool = False,
        geo_dataset: List[str] | None = None,
    ) -> RunResult:
        profile = DiscoveryProfile.from_yaml(Path(profile_path))
        return self.run_discover_profile(
            profile,
            out_root,
            run_id,
            neuronal_only=neuronal_only,
            geo_search=geo_search,
            geo_dataset=geo_dataset,
        )

    def run_discover_profile(
        self,
        profile: DiscoveryProfile,
        out_root: Path | None,
        run_id: str,
        *,
        neuronal_only: bool = False,
        geo_search: bool = False,
        geo_dataset: List[str] | None = None,
    ) -> RunResult:
        out_root = Path(out_root or DEFAULT_OUTPUT_DIR)
        run_dir = self._prepare_run_dir(out_root, run_id)
        self.logger.info("Running discovery profile %s", profile.id)

        marker_sets = {name: list(genes) for name, genes in profile.seed_signatures.items()}
        removed_signatures: List[str] = []
        if neuronal_only:
            marker_sets = {
                name: genes for name, genes in marker_sets.items() if name.lower() not in self.NON_NEURONAL_SIGNATURES
            }
            removed_signatures = sorted(set(profile.seed_signatures) - set(marker_sets))
            if not marker_sets:
                raise ValueError(
                    "Neuronal-only filter removed every marker set. "
                    "Provide at least one neuronal signature before enabling the filter."
                )

        geo_dataset = [accession for accession in (geo_dataset or []) if accession]
        per_dataset_contexts: List[Dict[str, object]] = []
        skipped_datasets: List[Dict[str, str]] = []
        warnings: List[str] = []
        geo_candidates: List[Dict[str, str]] = []
        if geo_dataset:
            dataset_scores_list: List[Dict[str, float]] = []
            for accession in geo_dataset:
                self.logger.info("Loading GEO dataset %s for public validation", accession)
                dataset = geo_loader.load_geo_dataset(accession)
                try:
                    real_result = real_data.score_real_dataset(
                        dataset,
                        marker_sets,
                        non_neuronal_signatures=self.NON_NEURONAL_SIGNATURES,
                    )
                except ValueError as exc:
                    self.logger.warning("Skipping dataset %s: %s", accession, exc)
                    skipped_datasets.append({"accession": accession, "reason": str(exc)})
                    continue
                cluster_summary = clustering_real.cluster_signatures(
                    real_result.per_cell_vectors,
                    real_result.signature_names,
                    cell_ids=real_result.cell_ids,
                )
                dataset_scores = real_result.dataset_scores
                dataset_verdict = verdicts.infer_verdict(dataset_scores)
                dataset_scores_list.append(dataset_scores)
                per_dataset_contexts.append(
                    {
                        "dataset": dataset,
                        "qc": real_result.qc_metrics,
                        "scores": dataset_scores,
                        "clusters": cluster_summary.clusters,
                        "cluster_metrics": cluster_summary.metrics,
                        "verdict": dataset_verdict,
                    }
                )
            scores = _average_scores(dataset_scores_list)
            signature_metrics = {
                "real_data": True,
                "per_dataset": [
                    {
                        "accession": ctx["dataset"].accession,
                        "cells_neuronal": ctx["qc"].get("cells_neuronal", 0),
                        "cluster_count": ctx["cluster_metrics"].get("cluster_count", 0),
                    }
                    for ctx in per_dataset_contexts
                ],
            }
            if not per_dataset_contexts:
                return self._build_skipped_result(
                    profile,
                    run_dir,
                    geo_candidates,
                    removed_signatures,
                    warnings,
                    skipped_datasets,
                    geo_dataset,
                )
        else:
            scores, signature_metrics = signatures.score_signatures(
                {"target_species": profile.target_species, "target_regions": profile.target_regions},
                marker_sets,
            )
        shortlist = self._build_shortlist(scores, profile.target_species)
        neuron_score = scores.get("Neuron")
        if neuronal_only and neuron_score is not None and neuron_score < 0.3:
            warning = f"Neuron signature scored {neuron_score:.2f} under neuronal-only filtering."
            warnings.append(warning)
            self.logger.warning(warning)

        aggregate_verdict = verdicts.infer_verdict(scores)
        if geo_search:
            from ..data_sources.geo_search import search_geo as geo_search_fn

            for species in profile.target_species:
                for region in profile.target_regions:
                    hits = geo_search_fn(species, region, max_results=3)
                    if hits:
                        geo_candidates.extend(hits)

        metrics = {
            "mode": "discover",
            "profile_id": profile.id,
            "run_id": run_id,
            "target_species": profile.target_species,
            "target_regions": profile.target_regions,
            "signatures": signature_metrics,
            "shortlist": shortlist,
            "verdict": consensus.infer_consensus([ctx["verdict"] for ctx in per_dataset_contexts])
            if per_dataset_contexts
            else aggregate_verdict.__dict__,
            "filters": {
                "neuronal_only": neuronal_only,
                "removed_signatures": removed_signatures,
                "geo_dataset": geo_dataset,
            },
            "warnings": warnings,
            "geo_search": {
                "enabled": geo_search,
                "results": geo_candidates,
            },
        }
        if per_dataset_contexts:
            metrics["per_dataset"] = []
            for ctx in per_dataset_contexts:
                dataset = ctx["dataset"]
                metrics["per_dataset"].append(
                    {
                        "dataset": {
                            "accession": dataset.accession,
                            "species": dataset.species,
                            "region": dataset.region,
                            "technology": dataset.technology,
                        },
                        "qc": ctx["qc"],
                        "scores": ctx["scores"],
                        "clusters": ctx["clusters"],
                        "verdict": ctx["verdict"].__dict__,
                    }
                )
            metrics["consensus"] = metrics["verdict"]
            if skipped_datasets:
                metrics["skipped_datasets"] = skipped_datasets

        sections = [
            templates.summary_section(profile.title, "discover", run_id),
        ]
        if per_dataset_contexts:
            for ctx in per_dataset_contexts:
                dataset = ctx["dataset"]
                sections.append(templates.data_validation_section(dataset, ctx["qc"]))
                sections.append(templates.cluster_section(ctx["clusters"]))
                sections.append(templates.signature_real_section(ctx["scores"], ctx["qc"]))
                sections.append(templates.verdict_section(ctx["verdict"], public_data=True))
            sections.append(templates.consensus_section(metrics["verdict"]))

        sections.append(
            templates.discovery_section(profile, shortlist, filters=metrics["filters"], warnings=warnings),
        )
        if not per_dataset_contexts:
            sections.append(templates.signatures_section(scores, signature_metrics))
            sections.append(templates.verdict_section(aggregate_verdict, False))
        if geo_candidates:
            sections.append(templates.geo_section(geo_candidates))
        if skipped_datasets:
            sections.append(templates.skipped_section(skipped_datasets))
        sections.append(templates.conclusion_section("Discovery stub completed successfully."))
        report_path = write_report_md(run_dir, sections)
        metrics_path = run_dir / "metrics.json"
        write_json(metrics_path, metrics)
        return RunResult(run_id=run_id, run_dir=run_dir, report_path=report_path, metrics_path=metrics_path)

    @staticmethod
    def _build_shortlist(scores: Dict[str, float], species: Iterable[str]) -> List[Dict[str, object]]:
        ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        shortlist: List[Dict[str, object]] = []
        for specie in species:
            for signature, value in ordered[:3]:
                shortlist.append({"species": specie, "signature": signature, "score": value})
        return shortlist

    def _build_skipped_result(
        self,
        profile: DiscoveryProfile,
        run_dir: Path,
        geo_candidates: List[Dict[str, str]],
        removed_signatures: List[str],
        warnings: List[str],
        skipped_datasets: List[Dict[str, str]],
        geo_dataset: List[str],
    ) -> RunResult:
        metrics = {
            "mode": "discover",
            "profile_id": profile.id,
            "run_id": run_dir.name,
            "target_species": profile.target_species,
            "target_regions": profile.target_regions,
            "signatures": {},
            "shortlist": [],
            "verdict": {
                "consensus_code": "no_support",
                "confidence": "low",
                "justification": "All requested GEO datasets lacked usable expression matrices.",
                "support": {},
            },
            "filters": {
                "neuronal_only": False,
                "removed_signatures": removed_signatures,
                "geo_dataset": geo_dataset,
            },
            "warnings": warnings,
            "geo_search": {"enabled": False, "results": geo_candidates},
            "skipped_datasets": skipped_datasets,
        }
        sections = [
            templates.summary_section(profile.title, "discover", run_dir.name),
            templates.discovery_section(profile, [], filters=metrics["filters"], warnings=warnings),
            templates.skipped_section(skipped_datasets),
            templates.conclusion_section(
                "Run ended without public-data validation because no expression matrices were detected. "
                "Be sure to place expression.tsv files under data/geo_cache/<GSE>/."
            ),
        ]
        report_path = write_report_md(run_dir, sections)
        metrics_path = run_dir / "metrics.json"
        write_json(metrics_path, metrics)
        return RunResult(run_id=run_dir.name, run_dir=run_dir, report_path=report_path, metrics_path=metrics_path)


def _average_scores(score_dicts: List[Dict[str, float]]) -> Dict[str, float]:
    if not score_dicts:
        return {}
    aggregate: Dict[str, float] = {}
    for scores in score_dicts:
        for name, value in scores.items():
            aggregate[name] = aggregate.get(name, 0.0) + value
    total = len(score_dicts)
    return {name: round(value / total, 3) for name, value in aggregate.items()}
