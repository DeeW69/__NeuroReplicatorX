from __future__ import annotations

import random
from typing import Any, Dict, Iterable, Tuple


def score_signatures(data: Dict[str, Any], marker_sets: Dict[str, Iterable[str]]) -> Tuple[Dict[str, float], Dict[str, Any]]:
    """Generate deterministic signature scores based on the marker content."""
    seed = sum(len(list(genes)) for genes in marker_sets.values())
    rng = random.Random(seed)
    scores: Dict[str, float] = {}
    for name in sorted(marker_sets):
        scores[name] = round(rng.random(), 3)
    metrics = {
        "signature_count": len(scores),
        "seed": seed,
    }
    return scores, metrics
