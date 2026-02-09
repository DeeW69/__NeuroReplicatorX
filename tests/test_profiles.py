from __future__ import annotations

from pathlib import Path

import pytest

from neuroreplicatorx.core.discovery_profile import DiscoveryProfile
from neuroreplicatorx.core.study_profile import StudyProfile


def test_study_profile_loads() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    study_dir = repo_root / "studies" / "mouse_mea_pallial_subpallial"
    profile = StudyProfile.from_directory(study_dir)
    assert profile.marker_sets["Glu"] == ["Slc17a6", "Slc17a7"]


def test_study_profile_validation(tmp_path: Path) -> None:
    study_yaml = tmp_path / "study.yaml"
    study_yaml.write_text(
        """id: test
title: Test
species_source: mouse
datasets: []
regions: [A]
analysis_recipe: {}""",
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        StudyProfile.from_yaml(study_yaml, marker_sets={"sig": ["Gene"]})


def test_discovery_profile_validation(tmp_path: Path) -> None:
    discovery_yaml = tmp_path / "discovery.yaml"
    discovery_yaml.write_text("title: Missing id", encoding="utf-8")
    with pytest.raises(ValueError):
        DiscoveryProfile.from_yaml(discovery_yaml)
