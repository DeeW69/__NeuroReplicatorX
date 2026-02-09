from __future__ import annotations

from datetime import datetime


def timestamp_id(prefix: str | None = None) -> str:
    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    return f"{prefix}-{stamp}" if prefix else stamp
