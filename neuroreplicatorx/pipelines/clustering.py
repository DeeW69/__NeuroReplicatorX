from __future__ import annotations

from typing import Any, Dict, List, Tuple


def run_clustering(data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, int]]:
    """Produce deterministic mock clusters based on anatomical regions."""
    regions: List[str] = data.get("regions", ["unspecified"])
    clusters = [
        {
            "cluster_id": f"CL_{idx+1}",
            "region": region,
            "size": 50 + 5 * idx,
        }
        for idx, region in enumerate(regions)
    ]
    metrics = {"cluster_count": len(clusters)}
    updated = dict(data)
    updated["clusters"] = clusters
    return updated, metrics
