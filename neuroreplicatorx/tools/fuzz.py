from __future__ import annotations

import csv
import json
import random
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import List, Sequence

from ..core.discovery_profile import DiscoveryProfile
from ..core.runner import Runner
from ..utils import time as time_utils
from ..utils.files import ensure_dir


@dataclass
class FuzzSettings:
    profile_path: Path
    trials: int
    seed: int
    output_dir: Path
    species_pool: List[str]
    region_pool: List[str]
    max_species: int
    max_regions: int
    geo_dataset_pool: List[str]
    max_geo_datasets: int
    neuronal_only: bool
    geo_search: bool
    fail_fast: bool


class FuzzRunner:
    """Execute multiple discovery runs with randomized species/regions."""

    def __init__(self, settings: FuzzSettings) -> None:
        self.settings = settings
        self.base_profile = DiscoveryProfile.from_yaml(settings.profile_path)
        self.rng = random.Random(settings.seed)
        self.species_pool = settings.species_pool or list(self.base_profile.target_species)
        self.region_pool = settings.region_pool or list(self.base_profile.target_regions)
        if not self.species_pool:
            raise ValueError("Species pool is empty; provide --species-pool or configure profile.")
        if not self.region_pool:
            raise ValueError("Region pool is empty; provide --region-pool or configure profile.")

    def run(self) -> Path:
        run_name = time_utils.timestamp_id(prefix="fuzz")
        run_root = ensure_dir(self.settings.output_dir / run_name)
        summary: List[dict] = []
        for trial_idx in range(1, self.settings.trials + 1):
            trial_id = f"trial_{trial_idx:03d}"
            species = self._sample_pool(self.species_pool, self.settings.max_species)
            regions = self._sample_pool(self.region_pool, self.settings.max_regions)
            geo_datasets = self._sample_geo_datasets()
            trial_profile = replace(self.base_profile, target_species=species, target_regions=regions)
            runner = Runner()
            start = time.perf_counter()
            try:
                result = runner.run_discover_profile(
                    trial_profile,
                    run_root,
                    trial_id,
                    neuronal_only=self.settings.neuronal_only,
                    geo_search=self.settings.geo_search,
                    geo_dataset=geo_datasets,
                )
                runtime = time.perf_counter() - start
                metrics = json.loads(result.metrics_path.read_text(encoding="utf-8"))
                entry = self._build_summary_entry(
                    trial_id,
                    species,
                    regions,
                    geo_datasets,
                    runtime,
                    True,
                    "",
                    metrics,
                )
            except Exception as exc:  # pragma: no cover - logged by summary
                runtime = time.perf_counter() - start
                entry = self._build_summary_entry(
                    trial_id,
                    species,
                    regions,
                    geo_datasets,
                    runtime,
                    False,
                    str(exc),
                    None,
                )
                summary.append(entry)
                if self.settings.fail_fast:
                    self._write_summary(run_root, summary)
                    return run_root
                continue

            summary.append(entry)

        self._write_summary(run_root, summary)
        return run_root

    def _sample_pool(self, pool: Sequence[str], max_items: int) -> List[str]:
        limit = max(1, min(max_items, len(pool)))
        count = self.rng.randint(1, limit)
        return sorted(self.rng.sample(pool, count))

    def _sample_geo_datasets(self) -> List[str]:
        pool = self.settings.geo_dataset_pool
        if not pool or self.settings.max_geo_datasets <= 0:
            return []
        limit = min(self.settings.max_geo_datasets, len(pool))
        count = self.rng.randint(0, limit)
        if count == 0:
            return []
        return sorted(self.rng.sample(pool, count))

    def _build_summary_entry(
        self,
        trial_id: str,
        species: List[str],
        regions: List[str],
        geo_datasets: List[str],
        runtime: float,
        success: bool,
        reason: str,
        metrics: dict | None,
    ) -> dict:
        cells = self._extract_cells(metrics) if metrics else None
        cluster_count = self._extract_cluster_count(metrics) if metrics else None
        verdict_code = self._extract_verdict(metrics) if metrics else None
        return {
            "trial_id": trial_id,
            "species": ",".join(species),
            "regions": ",".join(regions),
            "geo_datasets": ",".join(geo_datasets),
            "success": success,
            "skip_reason": reason,
            "cells_neuronal": cells,
            "cluster_count": cluster_count,
            "consensus_verdict_code": verdict_code,
            "runtime_sec": round(runtime, 3),
            "neuronal_only": self.settings.neuronal_only,
            "geo_search": self.settings.geo_search,
        }

    def _extract_cells(self, metrics: dict) -> int:
        per_dataset = metrics.get("per_dataset")
        if isinstance(per_dataset, list) and per_dataset:
            return sum(entry.get("qc", {}).get("cells_neuronal", 0) for entry in per_dataset)
        signatures = metrics.get("signatures") or {}
        for key in ("cells_neuronal", "cells_scored"):
            value = signatures.get(key)
            if isinstance(value, (int, float)):
                return int(value)
        return 0

    def _extract_cluster_count(self, metrics: dict) -> int:
        per_dataset = metrics.get("per_dataset")
        if isinstance(per_dataset, list) and per_dataset:
            return sum(entry.get("cluster_count", 0) for entry in per_dataset)
        return 0

    def _extract_verdict(self, metrics: dict) -> str | None:
        consensus = metrics.get("consensus")
        if isinstance(consensus, dict):
            return consensus.get("consensus_code")
        verdict = metrics.get("verdict")
        if isinstance(verdict, dict):
            return verdict.get("consensus_code") or verdict.get("verdict_code")
        return None

    def _write_summary(self, run_root: Path, summary: List[dict]) -> None:
        ensure_dir(run_root)
        json_path = run_root / "summary.json"
        csv_path = run_root / "summary.csv"
        json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        if summary:
            fieldnames = list(summary[0].keys())
            with csv_path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(summary)
        else:
            csv_path.write_text("trial_id,success\n", encoding="utf-8")
