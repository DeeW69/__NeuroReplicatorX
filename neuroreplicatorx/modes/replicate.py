from __future__ import annotations

from pathlib import Path

from ..core.runner import RunResult, Runner


def execute(study_dir: Path, output: Path, run_id: str) -> RunResult:
    """Entry point for the replicate mode."""
    runner = Runner()
    return runner.run_replicate(study_dir, output, run_id)
