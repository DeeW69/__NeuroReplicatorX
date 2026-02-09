from __future__ import annotations

from pathlib import Path
from typing import List

from ..core.runner import RunResult, Runner


def execute(
    profile_path: Path,
    output: Path,
    run_id: str,
    *,
    neuronal_only: bool = False,
    geo_search: bool = False,
    geo_dataset: List[str] | None = None,
) -> RunResult:
    """Entry point for the discover mode."""
    runner = Runner()
    return runner.run_discover(
        profile_path,
        output,
        run_id,
        neuronal_only=neuronal_only,
        geo_search=geo_search,
        geo_dataset=geo_dataset,
    )
