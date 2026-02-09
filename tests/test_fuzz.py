from __future__ import annotations

import json
from pathlib import Path

from neuroreplicatorx.cli import _normalize_pool
from neuroreplicatorx.tools.fuzz import FuzzRunner, FuzzSettings


def test_fuzz_runner_creates_summary(tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    profile = repo_root / "studies" / "_examples" / "discovery_mouse_to_rat.yaml"
    settings = FuzzSettings(
        profile_path=profile,
        trials=2,
        seed=0,
        output_dir=tmp_path,
        species_pool=["rat"],
        region_pool=["Amygdala"],
        max_species=1,
        max_regions=1,
        geo_dataset_pool=[],
        max_geo_datasets=0,
        neuronal_only=False,
        geo_search=False,
        fail_fast=False,
    )
    runner = FuzzRunner(settings)
    run_dir = runner.run()

    summary_json = run_dir / "summary.json"
    summary_csv = run_dir / "summary.csv"
    assert summary_json.exists()
    assert summary_csv.exists()

    data = json.loads(summary_json.read_text(encoding="utf-8"))
    assert len(data) == 2
    trial_dir = run_dir / "trial_001"
    assert (trial_dir / "report.md").exists()


def test_normalize_pool_supports_csv():
    result = _normalize_pool(["rat, mouse", "primate"])
    assert result == ["rat", "mouse", "primate"]
