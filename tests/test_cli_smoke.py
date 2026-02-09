from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_cli_smoke(tmp_path) -> None:
    repo_root = Path(__file__).resolve().parents[1]
    study_dir = repo_root / "studies" / "mouse_mea_pallial_subpallial"
    run_id = "pytest-cli"
    output_dir = tmp_path / "outputs"

    cmd = [
        sys.executable,
        "-m",
        "neuroreplicatorx",
        "replicate",
        "--study",
        str(study_dir),
        "--run-id",
        run_id,
        "--output",
        str(output_dir),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr

    run_path = output_dir / run_id
    assert (run_path / "report.md").exists()
    assert (run_path / "metrics.json").exists()
