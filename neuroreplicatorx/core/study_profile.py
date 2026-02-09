from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

from neuroreplicatorx.utils import files as file_utils


@dataclass
class StudyProfile:
    id: str
    title: str
    species_source: str
    datasets: List[str]
    regions: List[str]
    marker_sets: Dict[str, List[str]]
    analysis_recipe: Dict[str, Any]

    @classmethod
    def from_yaml(cls, path: Path, marker_sets: Dict[str, List[str]] | None = None) -> "StudyProfile":
        data = file_utils.load_yaml(path)
        resolved_markers = dict(data.get("marker_sets", {}) or {})
        if marker_sets is not None:
            resolved_markers = marker_sets
        instance = cls(
            id=str(data.get("id", "")).strip(),
            title=str(data.get("title", "")).strip(),
            species_source=str(data.get("species_source", "")).strip(),
            datasets=list(data.get("datasets", []) or []),
            regions=list(data.get("regions", []) or []),
            marker_sets=resolved_markers,
            analysis_recipe=dict(data.get("analysis_recipe", {}) or {}),
        )
        instance.validate()
        return instance

    @classmethod
    def from_directory(cls, study_dir: Path) -> "StudyProfile":
        study_dir = Path(study_dir)
        study_yaml = study_dir / "study.yaml"
        markers_yaml = study_dir / "markers.yaml"
        if not study_yaml.exists():
            raise FileNotFoundError(f"Missing study.yaml in {study_dir}")
        marker_sets: Dict[str, List[str]] | None = None
        if markers_yaml.exists():
            marker_data = file_utils.load_yaml(markers_yaml)
            if not isinstance(marker_data, dict):
                raise ValueError("markers.yaml must contain a mapping of signature -> genes")
            marker_sets = {key: list(value or []) for key, value in marker_data.items()}
        return cls.from_yaml(study_yaml, marker_sets=marker_sets)

    def validate(self) -> None:
        missing = []
        if not self.id:
            missing.append("id")
        if not self.title:
            missing.append("title")
        if not self.species_source:
            missing.append("species_source")

        if missing:
            raise ValueError(f"StudyProfile missing required fields: {', '.join(missing)}")

        if not self.datasets:
            raise ValueError("StudyProfile requires at least one dataset accession (datasets)")
        if not self.regions:
            raise ValueError("StudyProfile requires at least one anatomical region (regions)")

        # marker_sets are OPTIONAL at the StudyProfile level (may live in markers.yaml)
        # We only enforce that, if present, it's a dict[str, list[str]].
        if self.marker_sets:
            if not isinstance(self.marker_sets, dict):
                raise ValueError("StudyProfile marker_sets must be a mapping (dict)")
            for k, v in self.marker_sets.items():
                if not isinstance(k, str) or not k.strip():
                    raise ValueError("StudyProfile marker_sets keys must be non-empty strings")
                if not isinstance(v, list) or not all(isinstance(g, str) for g in v):
                    raise ValueError(f"StudyProfile marker set '{k}' must be a list of gene symbols (strings)")
