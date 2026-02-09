from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Sequence

from ..core import verdicts


@dataclass
class ClusterSummary:
    clusters: List[Dict[str, object]]
    metrics: Dict[str, object]


def cluster_signatures(
    per_cell_vectors: Sequence[Sequence[float]],
    signature_names: Sequence[str],
    cell_ids: Sequence[str] | None = None,
    max_clusters: int = 4,
    iterations: int = 12,
) -> ClusterSummary:
    if not per_cell_vectors:
        return ClusterSummary(clusters=[], metrics={"cluster_count": 0})

    k = max(1, min(max_clusters, len(per_cell_vectors)))
    centroids = [list(vector) for vector in per_cell_vectors[:k]]
    assignments = [0] * len(per_cell_vectors)

    for _ in range(iterations):
        changed = False
        for idx, vector in enumerate(per_cell_vectors):
            best_cluster = _closest_centroid(vector, centroids)
            if assignments[idx] != best_cluster:
                assignments[idx] = best_cluster
                changed = True
        centroids = _recompute_centroids(per_cell_vectors, assignments, k)
        if not changed:
            break

    cluster_data: Dict[int, List[int]] = {i: [] for i in range(k)}
    for idx, cluster_id in enumerate(assignments):
        cluster_data[cluster_id].append(idx)

    clusters: List[Dict[str, object]] = []
    for cluster_id, indices in cluster_data.items():
        if not indices:
            continue
        signature_scores = _aggregate_cluster_scores(per_cell_vectors, indices, signature_names)
        cluster_verdict = verdicts.infer_verdict(signature_scores)
        clusters.append(
            {
                "cluster_id": f"C{len(clusters) + 1}",
                "size": len(indices),
                "signature_scores": signature_scores,
                "dominant_label": cluster_verdict.short_label,
                "verdict_code": cluster_verdict.verdict_code,
            }
        )

    metrics = {
        "cluster_count": len(clusters),
        "cell_count": len(per_cell_vectors),
    }

    return ClusterSummary(clusters=clusters, metrics=metrics)


def _closest_centroid(vector: Sequence[float], centroids: Sequence[Sequence[float]]) -> int:
    best_idx = 0
    best_distance = math.inf
    for idx, centroid in enumerate(centroids):
        distance = math.sqrt(sum((vector[i] - centroid[i]) ** 2 for i in range(len(vector))))
        if distance < best_distance:
            best_distance = distance
            best_idx = idx
    return best_idx


def _recompute_centroids(
    per_cell_vectors: Sequence[Sequence[float]],
    assignments: Sequence[int],
    k: int,
) -> List[List[float]]:
    dim = len(per_cell_vectors[0])
    centroids = [[0.0] * dim for _ in range(k)]
    counts = [0] * k
    for vector, cluster_id in zip(per_cell_vectors, assignments):
        counts[cluster_id] += 1
        for i, value in enumerate(vector):
            centroids[cluster_id][i] += value
    for idx in range(k):
        if counts[idx] == 0:
            centroids[idx] = list(per_cell_vectors[idx % len(per_cell_vectors)])
            continue
        centroids[idx] = [value / counts[idx] for value in centroids[idx]]
    return centroids


def _aggregate_cluster_scores(
    per_cell_vectors: Sequence[Sequence[float]],
    indices: Sequence[int],
    signature_names: Sequence[str],
) -> Dict[str, float]:
    totals = [0.0] * len(signature_names)
    for idx in indices:
        vector = per_cell_vectors[idx]
        for i, value in enumerate(vector):
            totals[i] += value
    size = len(indices)
    if size == 0:
        size = 1
    return {name: round(totals[i] / size, 3) for i, name in enumerate(signature_names)}
