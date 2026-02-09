from __future__ import annotations

import json
from pathlib import Path

from neuroreplicatorx.core.runner import Runner
from neuroreplicatorx.data_sources import geo_loader


def test_real_geo_scoring(tmp_path, monkeypatch):
    fixtures = Path(__file__).resolve().parent / "data" / "geo"
    monkeypatch.setenv("NRPX_GEO_CACHE", str(fixtures))

    profile_yaml = tmp_path / "discovery.yaml"
    profile_yaml.write_text(
        "\n".join(
            [
                "id: test_real",
                "title: Test real GEO scoring",
                "seed_signatures:",
                "  Glu:",
                "    - Slc17a6",
                "    - Slc17a7",
                "  GABA:",
                "    - Gad1",
                "    - Gad2",
                "  PallialLike:",
                "    - Tbr1",
                "  SubpallialLike:",
                "    - Dlx1",
                "target_species:",
                "  - rat",
                "target_regions:",
                "  - Amygdala",
                "search_constraints: {}",
            ]
        ),
        encoding="utf-8",
    )

    runner = Runner()
    result = runner.run_discover(
        profile_yaml,
        tmp_path,
        "realtest",
        neuronal_only=False,
        geo_search=False,
        geo_dataset=["GSETEST"],
    )

    metrics = json.loads(result.metrics_path.read_text(encoding="utf-8"))
    assert metrics["per_dataset"][0]["dataset"]["accession"] == "GSETEST"
    assert metrics["signatures"]["real_data"]
    assert metrics["per_dataset"][0]["qc"]["cells_neuronal"] >= 1
    assert result.report_path.exists()


def test_geo_loader_gene_first(monkeypatch):
    fixtures = Path(__file__).resolve().parent / "data" / "geo"
    monkeypatch.setenv("NRPX_GEO_CACHE", str(fixtures))
    dataset = geo_loader.load_geo_dataset("GSEGENE")
    assert len(dataset.cell_ids) == 2
    assert len(dataset.gene_names) >= 5
    assert dataset.expression[0]


def test_skipped_dataset(monkeypatch, tmp_path):
    fixtures = Path(__file__).resolve().parent / "data" / "geo"
    monkeypatch.setenv("NRPX_GEO_CACHE", str(fixtures))

    profile_yaml = tmp_path / "discovery.yaml"
    profile_yaml.write_text(
        "\n".join(
            [
                "id: test_skip",
                "title: Skip dataset test",
                "seed_signatures:",
                "  Glu:",
                "    - Slc17a6",
                "target_species:",
                "  - rat",
                "target_regions:",
                "  - Amygdala",
                "search_constraints: {}",
            ]
        ),
        encoding="utf-8",
    )

    runner = Runner()
    result = runner.run_discover(
        profile_yaml,
        tmp_path,
        "skiptest",
        neuronal_only=False,
        geo_search=False,
        geo_dataset=["GSEEMPTY", "GSETEST"],
    )
    metrics = json.loads(result.metrics_path.read_text(encoding="utf-8"))
    assert metrics["per_dataset"][0]["dataset"]["accession"] == "GSETEST"
    assert metrics["skipped_datasets"][0]["accession"] == "GSEEMPTY"
