from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple

from ..data_sources.geo_loader import GeoDataset


@dataclass
class RealDataMetrics:
    cells_initial: int
    cells_after_gene_qc: int
    cells_neuronal: int
    genes_initial: int
    genes_retained: int
    min_genes_per_cell: int
    min_cells_per_gene: int
    neuron_threshold: float
    signature_gene_coverage: Dict[str, int]

    def as_dict(self) -> Dict[str, float]:
        return {
            "cells_initial": self.cells_initial,
            "cells_after_gene_qc": self.cells_after_gene_qc,
            "cells_neuronal": self.cells_neuronal,
            "genes_initial": self.genes_initial,
            "genes_retained": self.genes_retained,
            "min_genes_per_cell": self.min_genes_per_cell,
            "min_cells_per_gene": self.min_cells_per_gene,
            "neuron_threshold": self.neuron_threshold,
            "signature_gene_coverage": self.signature_gene_coverage,
            "real_data": True,
        }


@dataclass
class RealDataResult:
    dataset_scores: Dict[str, float]
    qc_metrics: Dict[str, object]
    per_cell_vectors: List[List[float]]
    signature_names: List[str]
    cell_ids: List[str]
    per_cell_signature_map: Dict[str, List[float]]


def score_real_dataset(
    dataset: GeoDataset,
    marker_sets: Dict[str, Iterable[str]],
    *,
    min_genes_per_cell: int = 200,
    min_cells_per_gene: int = 5,
    neuron_threshold: float = 0.3,
    non_neuronal_signatures: Iterable[str] | None = None,
) -> RealDataResult:
    """Score marker sets on a GEO dataset after minimal QC."""
    non_neuronal = {name.lower() for name in non_neuronal_signatures or []}
    expression = list(dataset.expression)
    cell_ids = list(dataset.cell_ids)
    genes = list(dataset.gene_names)
    gene_lower = list(dataset.gene_names_lower)

    if not expression:
        raise ValueError(f"Dataset {dataset.accession} does not contain expression profiles.")

    initial_cells = len(cell_ids)
    initial_genes = len(genes)

    expression, cell_ids = _filter_cells_by_gene_count(expression, cell_ids, min_genes_per_cell)
    min_cell_filter = min(min_cells_per_gene, max(1, len(cell_ids)))
    expression, genes, gene_lower = _filter_genes_by_cell_count(expression, genes, gene_lower, min_cell_filter)

    post_gene_filter_cells = len(expression)
    neuron_mask, neuron_scores = _neuron_mask(expression, marker_sets, non_neuronal, neuron_threshold)
    expression, cell_ids = _apply_mask(expression, cell_ids, neuron_mask)
    if not expression:
        raise ValueError("All cells were filtered out during neuronal QC; relax the thresholds or provide richer data.")

    coverage = _signature_gene_coverage(marker_sets, gene_lower)
    per_cell_scores = _per_cell_scores(expression, marker_sets)
    dataset_scores: Dict[str, float] = {}
    for signature, values in per_cell_scores.items():
        dataset_scores[signature] = round(sum(values) / len(values), 3) if values else 0.0

    metrics = RealDataMetrics(
        cells_initial=initial_cells,
        cells_after_gene_qc=post_gene_filter_cells,
        cells_neuronal=len(expression),
        genes_initial=initial_genes,
        genes_retained=len(genes),
        min_genes_per_cell=min_genes_per_cell,
        min_cells_per_gene=min_cells_per_gene,
        neuron_threshold=neuron_threshold,
        signature_gene_coverage=coverage,
    ).as_dict()

    metrics["cells_scored"] = len(expression)
    metrics["neuron_scores_preview"] = neuron_scores[:5]
    metrics["signature_count"] = len(marker_sets)

    signature_names = sorted(per_cell_scores.keys())
    per_cell_vectors: List[List[float]] = []
    cell_count = len(expression)
    for idx in range(cell_count):
        vector = [round(per_cell_scores[name][idx], 4) for name in signature_names]
        per_cell_vectors.append(vector)

    return RealDataResult(
        dataset_scores=dataset_scores,
        qc_metrics=metrics,
        per_cell_vectors=per_cell_vectors,
        signature_names=signature_names,
        cell_ids=list(cell_ids),
        per_cell_signature_map=per_cell_scores,
    )


def _filter_cells_by_gene_count(
    expression: List[Dict[str, float]],
    cell_ids: List[str],
    min_genes: int,
) -> Tuple[List[Dict[str, float]], List[str]]:
    max_genes = max(len(expr) for expr in expression)
    threshold = min(min_genes, max_genes)
    filtered_expression: List[Dict[str, float]] = []
    filtered_ids: List[str] = []
    for expr_map, cell_id in zip(expression, cell_ids):
        if len(expr_map) >= threshold:
            filtered_expression.append(expr_map)
            filtered_ids.append(cell_id)
    if not filtered_expression:
        return expression, cell_ids
    return filtered_expression, filtered_ids


def _filter_genes_by_cell_count(
    expression: List[Dict[str, float]],
    genes: List[str],
    gene_lower: List[str],
    min_cells: int,
) -> Tuple[List[Dict[str, float]], List[str], List[str]]:
    counts: Dict[str, int] = {}
    for expr in expression:
        for gene in expr:
            counts[gene] = counts.get(gene, 0) + 1
    keep = {gene for gene, count in counts.items() if count >= min_cells}
    if not keep:
        keep = set(counts.keys())
    filtered_expression = [{gene: value for gene, value in expr.items() if gene in keep} for expr in expression]
    filtered_gene_lower = [g for g in gene_lower if g in keep]
    filtered_genes = []
    for name, name_lower in zip(genes, gene_lower):
        if name_lower in keep:
            filtered_genes.append(name)
    return filtered_expression, filtered_genes, filtered_gene_lower


def _neuron_mask(
    expression: List[Dict[str, float]],
    marker_sets: Dict[str, Iterable[str]],
    non_neuronal_signatures: set[str],
    threshold: float,
) -> Tuple[List[bool], List[float]]:
    neuronal_genes: List[str] = []
    for name, genes in marker_sets.items():
        if name.lower() in non_neuronal_signatures:
            continue
        neuronal_genes.extend(g.lower() for g in genes)
    if not neuronal_genes:
        return [True] * len(expression), [0.0] * len(expression)

    neuron_scores: List[float] = []
    mask: List[bool] = []
    for expr in expression:
        values = [expr.get(gene, 0.0) for gene in neuronal_genes]
        if not values:
            neuron_score = 0.0
        else:
            neuron_score = sum(values) / len(values)
        neuron_scores.append(round(neuron_score, 3))
        mask.append(neuron_score >= threshold)
    return mask, neuron_scores


def _apply_mask(
    expression: List[Dict[str, float]],
    cell_ids: List[str],
    mask: List[bool],
) -> Tuple[List[Dict[str, float]], List[str]]:
    filtered_expression: List[Dict[str, float]] = []
    filtered_ids: List[str] = []
    for expr, cell_id, keep in zip(expression, cell_ids, mask):
        if keep:
            filtered_expression.append(expr)
            filtered_ids.append(cell_id)
    return filtered_expression, filtered_ids


def _per_cell_scores(
    expression: List[Dict[str, float]],
    marker_sets: Dict[str, Iterable[str]],
) -> Dict[str, List[float]]:
    scores: Dict[str, List[float]] = {}
    for signature, genes in marker_sets.items():
        gene_keys = [gene.lower() for gene in genes]
        per_cell: List[float] = []
        for expr in expression:
            if not gene_keys:
                per_cell.append(0.0)
                continue
            values = [expr.get(g, 0.0) for g in gene_keys]
            per_cell.append(sum(values) / len(gene_keys))
        scores[signature] = per_cell
    return scores


def _signature_gene_coverage(
    marker_sets: Dict[str, Iterable[str]],
    gene_lower: List[str],
) -> Dict[str, int]:
    available = set(gene_lower)
    coverage: Dict[str, int] = {}
    for signature, genes in marker_sets.items():
        coverage[signature] = sum(1 for gene in genes if gene.lower() in available)
    return coverage
