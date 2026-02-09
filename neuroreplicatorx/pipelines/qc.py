from __future__ import annotations

from typing import Any, Dict, Tuple


def run_qc(data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, float]]:
    """Simulate basic QC metrics from the provided data stub."""
    dataset_count = len(data.get("datasets", []))
    qc_metrics = {
        "datasets": dataset_count,
        "cells_retained_fraction": round(0.8 if dataset_count else 0.0, 3),
    }
    updated = dict(data)
    updated["qc_passed"] = dataset_count > 0
    return updated, qc_metrics
