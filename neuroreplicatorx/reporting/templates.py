from __future__ import annotations

from typing import Dict, Iterable, List, Sequence

from ..core.discovery_profile import DiscoveryProfile
from ..core.study_profile import StudyProfile
from ..core.verdicts import Verdict


def summary_section(title: str, mode: str, run_id: str) -> tuple[str, str]:
    body = f"Mode: **{mode}**\n\nRun ID: `{run_id}`\n\nStudy: {title}"
    return "Resume", body


def data_section(profile: StudyProfile, ortholog_mapping: Dict[str, str]) -> tuple[str, str]:
    lines = [
        f"- Species source: {profile.species_source}",
        f"- Regions: {', '.join(profile.regions)}",
        f"- Datasets: {', '.join(profile.datasets)}",
        f"- Marker genes tracked: {len(ortholog_mapping)}",
    ]
    return "Donnees", "\n".join(lines)


def qc_section(metrics: Dict[str, float]) -> tuple[str, str]:
    entries = "\n".join(f"- {key}: {value}" for key, value in metrics.items())
    return "QC", entries


def clustering_section(metrics: Dict[str, int], clusters: Iterable[Dict[str, object]]) -> tuple[str, str]:
    cluster_lines = [
        f"  - {cluster['cluster_id']} ({cluster['region']}, size={cluster['size']})" for cluster in clusters
    ]
    body = "\n".join([f"- Cluster count: {metrics.get('cluster_count', 0)}", "- Clusters:"] + cluster_lines)
    return "Clustering", body


def signatures_section(scores: Dict[str, float], metrics: Dict[str, object]) -> tuple[str, str]:
    score_lines = [f"- {name}: {score}" for name, score in sorted(scores.items())]
    header = f"Signature evaluations (n={metrics.get('signature_count', 0)}):"
    body = "\n".join([header] + score_lines)
    return "Signatures", body


def signature_real_section(scores: Dict[str, float], qc_metrics: Dict[str, object]) -> tuple[str, str]:
    cells = qc_metrics.get("cells_neuronal", qc_metrics.get("cells_scored", 0))
    lines = [
        "Scores derived from public GEO expression data.",
        f"Cells analyzed after QC: {cells}",
        "Signature averages:",
    ]
    for name, value in sorted(scores.items()):
        lines.append(f"- {name}: {value}")
    return "Signature Scores (Real Data)", "\n".join(lines)


def discovery_section(
    profile: DiscoveryProfile,
    shortlist: List[Dict[str, object]],
    *,
    filters: Dict[str, object] | None = None,
    warnings: Sequence[str] | None = None,
) -> tuple[str, str]:
    shortlist_lines = [f"- {item['species']}: {item['signature']} (score={item['score']})" for item in shortlist]
    header = "\n".join(
        [
            f"Targets: {', '.join(profile.target_species)}",
            f"Regions: {', '.join(profile.target_regions)}",
            "Recommended priority: rat Amygdala > rat BNST > rat Hypothalamus > primate Amygdala.",
        ]
    )
    body_lines = [header, "Shortlist:"] + shortlist_lines
    if filters:
        if filters.get("neuronal_only"):
            removed = filters.get("removed_signatures") or []
            removed_text = f" Removed signatures: {', '.join(removed)}." if removed else ""
            body_lines.append(f"- Neuronal-only filter applied.{removed_text}")
        if filters.get("geo_dataset"):
            dataset_ids = filters["geo_dataset"]
            if isinstance(dataset_ids, (list, tuple)):
                dataset_text = ", ".join(dataset_ids)
            else:
                dataset_text = str(dataset_ids)
            body_lines.append(f"- Public dataset selected: {dataset_text}")
    if warnings:
        body_lines.append("Warnings:")
        body_lines.extend(f"  - {note}" for note in warnings)
    return "Decouverte", "\n".join(body_lines)


def conclusion_section(message: str) -> tuple[str, str]:
    return "Conclusion", message


def verdict_section(verdict: Verdict, public_data: bool = False) -> tuple[str, str]:
    totals = verdict.score_totals
    qualifier = "supported by public data validation" if public_data else "based on heuristic scoring"
    body = "\n".join(
        [
            f"Verdict: **{verdict.short_label}** (`{verdict.verdict_code}`)",
            f"{verdict.scientific_interpretation} This interpretation is {qualifier}.",
            "Score totals:",
            f"- Glial: {totals['glial']}",
            f"- Pallial-like: {totals['pallial_like']}",
            f"- Subpallial-like: {totals['subpallial_like']}",
        ]
    )
    return "Verdict & Interpretation", body


def geo_section(candidates: List[Dict[str, str]]) -> tuple[str, str]:
    if not candidates:
        return "GEO Candidates", "No GEO hits matched the filters."
    lines = []
    for item in candidates:
        lines.append(
            f"- {item.get('accession')} ({item.get('species')}) "
            f"[{item.get('technology')}] ~{item.get('approx_samples')} samples"
        )
        if item.get("title"):
            lines.append(f"  {item['title']}")
        if item.get("region_hint"):
            lines.append(f"  Region hint: {item['region_hint']}")
    return "GEO Candidates", "\n".join(lines)


def data_validation_section(dataset, qc_metrics: Dict[str, object]) -> tuple[str, str]:
    body = "\n".join(
        [
            "Public GEO validation activated.",
            f"- Dataset: {getattr(dataset, 'accession', 'n/a')}",
            f"- Species: {getattr(dataset, 'species', 'n/a') or 'n/a'}",
            f"- Region (reported): {getattr(dataset, 'region', 'n/a') or 'n/a'}",
            f"- Technology: {getattr(dataset, 'technology', 'n/a') or 'n/a'}",
            f"- Cells analysed: {qc_metrics.get('cells_neuronal', qc_metrics.get('cells_scored', 'n/a'))}",
            f"- Genes retained: {qc_metrics.get('genes_retained', 'n/a')} / {qc_metrics.get('genes_initial', 'n/a')}",
        ]
    )
    return "Data Validation (Public GEO)", body


def cluster_section(clusters: List[Dict[str, object]]) -> tuple[str, str]:
    if not clusters:
        return "Cluster Overview", "Clustering did not produce stable groups."
    lines = ["Cluster-level signature averages:"]
    for cluster in clusters:
        lines.append(
            f"- {cluster['cluster_id']} (n={cluster['size']}) → {cluster['dominant_label']} [{cluster['verdict_code']}]"
        )
        for name, value in cluster["signature_scores"].items():
            lines.append(f"    · {name}: {value}")
    return "Cluster Overview", "\n".join(lines)


def consensus_section(consensus_data: Dict[str, object]) -> tuple[str, str]:
    body = "\n".join(
        [
            "Cross-dataset consensus verdict:",
            f"- Verdict: {consensus_data.get('consensus_code', 'inconclusive')}",
            f"- Confidence: {consensus_data.get('confidence', 'low')}",
            f"- Justification: {consensus_data.get('justification', 'n/a')}",
        ]
    )
    return "Cross-dataset Consensus", body


def skipped_section(skipped: List[Dict[str, str]]) -> tuple[str, str]:
    lines = ["Some GEO datasets were skipped:"]
    for entry in skipped:
        lines.append(f"- {entry.get('accession')}: {entry.get('reason', 'unknown reason')}")
    return "Skipped GEO datasets", "\n".join(lines)
