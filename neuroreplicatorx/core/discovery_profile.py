from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

from ..utils.files import load_yaml


@dataclass
class DiscoveryProfile:
    """Represents a guided discovery search configuration."""

    id: str
    title: str
    seed_signatures: Dict[str, List[str]]
    target_species: List[str]
    target_regions: List[str]
    search_constraints: Dict[str, object]

    @classmethod
    def from_yaml(cls, path: Path) -> "DiscoveryProfile":
        data = load_yaml(path)
        instance = cls(
            id=data.get("id", ""),
            title=data.get("title", ""),
            seed_signatures={k: list(v) for k, v in (data.get("seed_signatures") or {}).items()},
            target_species=list(data.get("target_species", [])),
            target_regions=list(data.get("target_regions", [])),
            search_constraints=dict(data.get("search_constraints", {})),
        )
        instance.validate()
        return instance

    def validate(self) -> None:
        missing = [field for field in ("id", "title") if not getattr(self, field)]
        if missing:
            raise ValueError(f"DiscoveryProfile missing required fields: {', '.join(missing)}")
        if not self.seed_signatures:
            raise ValueError("DiscoveryProfile requires at least one seed signature")
        if not self.target_species:
            raise ValueError("DiscoveryProfile requires target species")
        if not self.target_regions:
            raise ValueError("DiscoveryProfile requires target regions")
