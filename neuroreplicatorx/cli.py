from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional

import typer

from neuroreplicatorx.core.runner import Runner
from neuroreplicatorx.core.discovery_profile import DiscoveryProfile
from neuroreplicatorx.core.study_profile import StudyProfile
from neuroreplicatorx.utils import files as file_utils
from neuroreplicatorx.utils import time as time_utils
from neuroreplicatorx.tools.fuzz import FuzzRunner, FuzzSettings

app = typer.Typer(help="NeuroReplicatorX CLI - replicate & discover workflows")

DEFAULT_OUTPUT_DIR = Path("outputs")
DEFAULT_SPECIES_POOL = ["rat", "mouse", "primate", "human"]
DEFAULT_REGION_POOL = ["Amygdala", "BNST", "Hypothalamus", "Hippocampus", "Cortex"]


def _setup_logging(log_level: str) -> None:
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(levelname)s - %(message)s",
    )


def _normalize_pool(values: List[str], fallback: List[str] | None = None) -> List[str]:
    if not values:
        return list(fallback) if fallback else []
    normalized: List[str] = []
    for value in values:
        parts = [part.strip() for part in value.split(",") if part.strip()]
        if parts:
            normalized.extend(parts)
    return normalized or list(fallback)


@app.command()
def replicate(
    study: Path = typer.Option(..., "--study", "-s", exists=True, file_okay=False, dir_okay=True, help="Path to a study directory (contains study.yaml)"),
    output: Path = typer.Option(DEFAULT_OUTPUT_DIR, "--output", "-o", help="Output directory root"),
    run_id: Optional[str] = typer.Option(None, "--run-id", help="Run identifier (default: auto timestamp)"),
    log_level: str = typer.Option("INFO", "--log-level", help="Logging level (DEBUG, INFO, WARNING, ERROR)"),
) -> None:
    """Run the replication workflow from a study directory."""
    _setup_logging(log_level)

    resolved_run_id = run_id or time_utils.timestamp_id(prefix="replicate")
    runner = Runner()
    result = runner.run_replicate(study, output, resolved_run_id)

    typer.echo(f"Report written to {result.report_path}")
    typer.echo(f"Metrics written to {result.metrics_path}")


@app.command()
def discover(
    profile: Optional[Path] = typer.Option(None, "--profile", "-p", exists=True, file_okay=True, dir_okay=False, help="Path to a discovery profile YAML"),
    from_study: Optional[Path] = typer.Option(None, "--from-study", exists=True, file_okay=False, dir_okay=True, help="Create a discovery profile from an existing study directory"),
    target_species: List[str] = typer.Option([], "--target-species", help="Target species (repeatable). Example: --target-species rat"),
    target_region: List[str] = typer.Option([], "--target-region", help="Target regions (repeatable). Prioritise Amygdala, BNST, Hypothalamus (rat) before primate targets."),
    geo_dataset: List[str] = typer.Option(
        [],
        "--geo-dataset",
        help="Repeatable GEO accession (GSExxxxx) to load public expression data for validation.",
    ),
    output: Path = typer.Option(DEFAULT_OUTPUT_DIR, "--output", "-o", help="Output directory root"),
    run_id: Optional[str] = typer.Option(None, "--run-id", help="Run identifier (default: auto timestamp)"),
    neuronal_only: bool = typer.Option(False, "--neuronal-only", help="Ignore glial marker sets (Astrocyte/Oligodendrocyte/Microglia)"),
    geo_search: bool = typer.Option(False, "--geo-search", help="Query GEO for matching snRNA-seq/scRNA-seq datasets"),
    log_level: str = typer.Option("INFO", "--log-level", help="Logging level (DEBUG, INFO, WARNING, ERROR)"),
) -> None:
    """Run the discovery workflow from a discovery profile YAML or from an existing study (as seed)."""
    _setup_logging(log_level)

    # Enforce mutually exclusive inputs
    if (profile is None and from_study is None) or (profile is not None and from_study is not None):
        raise typer.BadParameter("Provide exactly one of --profile or --from-study")

    resolved_run_id = run_id or time_utils.timestamp_id(prefix="discover")
    runner = Runner()

    if profile is not None:
        result = runner.run_discover(
            profile,
            output,
            resolved_run_id,
            neuronal_only=neuronal_only,
            geo_search=geo_search,
            geo_dataset=geo_dataset,
        )
        typer.echo(f"Report written to {result.report_path}")
        typer.echo(f"Metrics written to {result.metrics_path}")
        return

    # from_study mode
    assert from_study is not None

    # Load StudyProfile + marker sets (markers.yaml)
    study_yaml = from_study / "study.yaml"
    markers_yaml = from_study / "markers.yaml"

    if not study_yaml.exists():
        raise typer.BadParameter(f"Study directory missing study.yaml: {study_yaml}")
    if not markers_yaml.exists():
        raise typer.BadParameter(f"Study directory missing markers.yaml: {markers_yaml}")

    study_prof = StudyProfile.from_yaml(study_yaml)
    markers_data = file_utils.load_yaml(markers_yaml)
    marker_sets = dict(markers_data) if isinstance(markers_data, dict) else {}

    if not marker_sets:
        raise typer.BadParameter("markers.yaml must contain at least one marker set (dict of signature -> gene list)")

    # Default targets if not provided
    if not target_species:
        target_species = ["rat"]
    if not target_region:
        target_region = ["Hippocampus"]

    disc_prof = DiscoveryProfile(
        id=f"discover_from_{study_prof.id}",
        title=f"Discovery from seed study: {study_prof.title}",
        seed_signatures=marker_sets,
        target_species=list(target_species),
        target_regions=list(target_region),
        search_constraints={"seed_study": study_prof.id},
    )
    disc_prof.validate()

    # Run discovery directly from the in-memory profile
    result = runner.run_discover_profile(
        disc_prof,
        output,
        resolved_run_id,
        neuronal_only=neuronal_only,
        geo_search=geo_search,
        geo_dataset=geo_dataset,
    )

    typer.echo(f"Report written to {result.report_path}")
    typer.echo(f"Metrics written to {result.metrics_path}")


@app.command("init-study")
def init_study(
    new_id: str = typer.Argument(..., help="New study id (folder name)"),
    root: Path = typer.Option(Path("studies"), "--root", help="Studies root directory"),
    force: bool = typer.Option(False, "--force", help="Overwrite if study already exists"),
) -> None:
    """Create a new study skeleton under studies/."""
    study_dir = root / new_id
    if study_dir.exists() and not force:
        raise typer.BadParameter(f"Study already exists: {study_dir} (use --force to overwrite)")

    study_dir.mkdir(parents=True, exist_ok=True)

    (study_dir / "study.yaml").write_text(
        "id: {id}\n"
        "title: \"\"\n"
        "species_source: \"\"\n"
        "datasets: []\n"
        "regions: []\n"
        "analysis_recipe:\n"
        "  note: \"\"\n".format(id=new_id),
        encoding="utf-8",
    )
    (study_dir / "markers.yaml").write_text(
        "ExampleSignature:\n"
        "  - GeneA\n"
        "  - GeneB\n",
        encoding="utf-8",
    )
    (study_dir / "README.md").write_text(
        f"# {new_id}\n\nDescribe the study and expected outputs.\n",
        encoding="utf-8",
    )

    typer.echo(f"Study scaffold created: {study_dir}")


@app.command("init-discovery")
def init_discovery(
    path: Path = typer.Argument(..., help="Path of the discovery YAML to create"),
    force: bool = typer.Option(False, "--force", help="Overwrite if already exists"),
) -> None:
    """Create a minimal discovery profile YAML."""
    if path.exists() and not force:
        raise typer.BadParameter(f"File already exists: {path} (use --force to overwrite)")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "id: discovery_example\n"
        "title: \"\"\n"
        "seed_signatures:\n"
        "  Example:\n"
        "    - GeneA\n"
        "target_species:\n"
        "  - rat\n"
        "target_regions:\n"
        "  - Hippocampus\n"
        "search_constraints: {}\n",
        encoding="utf-8",
    )
    typer.echo(f"Discovery profile created: {path}")


@app.command("fuzz")
def fuzz(
    profile: Path = typer.Option(..., "--profile", "-p", exists=True, file_okay=True, dir_okay=False, help="Base discovery profile YAML"),
    trials: int = typer.Option(10, "--trials", help="Number of randomized trials to execute"),
    seed: int = typer.Option(42, "--seed", help="Random seed"),
    species_pool: Optional[List[str]] = typer.Option(
        None,
        "--species-pool",
        help="Repeatable list of species (e.g. --species-pool rat --species-pool mouse). Comma-separated values also supported.",
    ),
    region_pool: Optional[List[str]] = typer.Option(
        None,
        "--region-pool",
        help="Repeatable list of regions (e.g. --region-pool Amygdala --region-pool BNST). Comma-separated values also supported.",
    ),
    max_species: int = typer.Option(2, "--max-species", help="Maximum species sampled per trial"),
    max_regions: int = typer.Option(2, "--max-regions", help="Maximum regions sampled per trial"),
    geo_dataset: List[str] = typer.Option([], "--geo-dataset", help="Pool of GEO datasets for validation trials"),
    max_geo_datasets: int = typer.Option(1, "--max-geo-datasets", help="Maximum GEO datasets sampled per trial"),
    neuronal_only: bool = typer.Option(False, "--neuronal-only", help="Apply neuronal-only filter to each trial"),
    geo_search: bool = typer.Option(False, "--geo-search", help="Perform GEO search per trial"),
    fail_fast: bool = typer.Option(False, "--fail-fast", help="Stop on first failure"),
    output: Path = typer.Option(Path("outputs/fuzz"), "--output", "-o", help="Fuzz output root directory"),
    log_level: str = typer.Option("INFO", "--log-level", help="Logging level (DEBUG, INFO, WARNING, ERROR)"),
) -> None:
    """Run repeated discovery trials with randomized species/regions."""
    _setup_logging(log_level)
    species_values = _normalize_pool(species_pool or [], DEFAULT_SPECIES_POOL)
    region_values = _normalize_pool(region_pool or [], DEFAULT_REGION_POOL)
    geo_dataset_values = _normalize_pool(geo_dataset or [], [])
    settings = FuzzSettings(
        profile_path=profile,
        trials=trials,
        seed=seed,
        output_dir=output,
        species_pool=species_values,
        region_pool=region_values,
        max_species=max_species,
        max_regions=max_regions,
        geo_dataset_pool=geo_dataset_values,
        max_geo_datasets=max_geo_datasets,
        neuronal_only=neuronal_only,
        geo_search=geo_search,
        fail_fast=fail_fast,
    )
    fuzz_runner = FuzzRunner(settings)
    run_dir = fuzz_runner.run()
    typer.echo(f"Fuzz run complete. Artifacts stored in {run_dir}")
