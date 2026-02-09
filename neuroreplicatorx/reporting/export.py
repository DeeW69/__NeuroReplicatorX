from __future__ import annotations

from pathlib import Path
from typing import Iterable, Tuple

from ..utils.files import ensure_dir


Section = Tuple[str, str]


def write_report_md(out_dir: Path, sections: Iterable[Section]) -> Path:
    """Write a Markdown report composed of the provided sections."""
    out_dir = ensure_dir(out_dir)
    report_path = out_dir / "report.md"
    lines = ["# NeuroReplicatorX Run Report", ""]
    for title, body in sections:
        lines.append(f"## {title}")
        if body:
            lines.append(body)
        lines.append("")
    report_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    return report_path
