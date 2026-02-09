from __future__ import annotations

import csv
import gzip
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import requests

from ..config import DEFAULT_GEO_CACHE
from ..utils.files import ensure_dir, load_yaml
from . import geo_search


SERIES_MATRIX_URL = "https://ftp.ncbi.nlm.nih.gov/geo/series"


@dataclass
class GeoDataset:
    accession: str
    species: str
    region: str
    technology: str
    cell_ids: List[str]
    gene_names: List[str]
    gene_names_lower: List[str]
    expression: List[Dict[str, float]]  # per-cell sparse vectors keyed by gene (lowercase)

    @property
    def cell_count(self) -> int:
        return len(self.cell_ids)

    @property
    def gene_count(self) -> int:
        return len(self.gene_names)


def load_geo_dataset(accession: str, cache_dir: Path | None = None) -> GeoDataset:
    """Load a GEO dataset from cache (or download the matrix if available)."""
    base_dir = _resolve_cache_dir(cache_dir)
    dataset_dir = ensure_dir(base_dir / accession)

    metadata = _load_local_metadata(dataset_dir) or geo_search.fetch_geo_metadata(accession)
    expression_file = dataset_dir / "expression.tsv"

    if not expression_file.exists():
        downloaded = _download_series_matrix(accession, dataset_dir)
        if downloaded:
            _convert_series_matrix_to_tsv(downloaded, expression_file)

    if not expression_file.exists():
        raise FileNotFoundError(
            f"No cached expression.tsv found for {accession}. "
            f"Place a tab-delimited file in {dataset_dir} or provide a compatible matrix."
        )

    cell_ids, gene_names, gene_names_lower, expression = _load_expression_tsv(expression_file)

    return GeoDataset(
        accession=accession,
        species=metadata.get("species", ""),
        region=metadata.get("region", ""),
        technology=metadata.get("technology", ""),
        cell_ids=cell_ids,
        gene_names=gene_names,
        gene_names_lower=gene_names_lower,
        expression=expression,
    )


def _resolve_cache_dir(cache_dir: Path | None = None) -> Path:
    env_path = os.environ.get("NRPX_GEO_CACHE")
    if cache_dir:
        base = Path(cache_dir)
    elif env_path:
        base = Path(env_path)
    else:
        base = DEFAULT_GEO_CACHE
    return ensure_dir(base)


def _load_local_metadata(dataset_dir: Path) -> Dict[str, str]:
    yaml_path = dataset_dir / "metadata.yaml"
    json_path = dataset_dir / "metadata.json"
    if yaml_path.exists():
        return load_yaml(yaml_path)
    if json_path.exists():
        return json.loads(json_path.read_text(encoding="utf-8"))
    return {}


def _download_series_matrix(accession: str, dataset_dir: Path) -> Path | None:
    """Download the GEO series matrix if available."""
    series_prefix = f"{accession[:-3]}nnn"
    url = f"{SERIES_MATRIX_URL}/{series_prefix}/{accession}/matrix/{accession}_series_matrix.txt.gz"
    target_path = dataset_dir / f"{accession}_series_matrix.txt.gz"
    try:
        response = requests.get(url, timeout=20)
        response.raise_for_status()
        target_path.write_bytes(response.content)
        return target_path
    except Exception:
        return None


def _convert_series_matrix_to_tsv(matrix_path: Path, target_path: Path) -> None:
    """Convert a GEO series matrix (genes x samples) into a cached TSV file."""
    if not matrix_path or not matrix_path.exists():
        return

    with gzip.open(matrix_path, "rt", encoding="utf-8", errors="ignore") as handle:
        rows: List[List[str]] = []
        in_table = False
        for line in handle:
            if line.startswith("!series_matrix_table_begin"):
                in_table = True
                continue
            if line.startswith("!series_matrix_table_end"):
                break
            if not in_table:
                continue
            rows.append(line.strip().split("\t"))

    if not rows:
        return

    header = rows[0]
    cell_ids = header[1:]
    genes = []
    cell_values = [[] for _ in cell_ids]
    for row in rows[1:]:
        gene = row[0]
        genes.append(gene)
        values = row[1:]
        for idx, value in enumerate(values):
            if idx < len(cell_values):
                try:
                    cell_values[idx].append(float(value))
                except ValueError:
                    cell_values[idx].append(0.0)

    target_path.parent.mkdir(parents=True, exist_ok=True)
    with target_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["cell_id", *genes])
        for cell_id, values in zip(cell_ids, cell_values):
            writer.writerow([cell_id, *values])


def _load_expression_tsv(path: Path) -> Tuple[List[str], List[str], List[str], List[Dict[str, float]]]:
    with path.open("r", encoding="utf-8") as handle:
        reader = csv.reader(handle, delimiter="\t")
        header = next(reader, [])
        header = [item.strip() for item in header]
        if not header:
            raise ValueError(f"Expression file {path} is empty")

        first = header[0].lower()
        if first in {"cell_id", "cellid", "cell", "barcode"}:
            gene_names = [name.strip() for name in header[1:]]
            gene_names_lower = [name.lower() for name in gene_names]
            expression: List[Dict[str, float]] = []
            cell_ids: List[str] = []
            for row in reader:
                if not row:
                    continue
                cell_id = row[0].strip().strip('"')
                if not cell_id:
                    continue
                cell_ids.append(cell_id)
                values = row[1:]
                expr_map: Dict[str, float] = {}
                for gene, value in zip(gene_names_lower, values):
                    try:
                        val = float(value)
                    except ValueError:
                        val = 0.0
                    if val > 0:
                        expr_map[gene] = val
                expression.append(expr_map)
            return cell_ids, gene_names, gene_names_lower, expression

        if first in {"gene", "gene_id", "genes", "feature"}:
            cell_ids = [cell.strip().strip('"') for cell in header[1:]]
            expression = [dict() for _ in cell_ids]
            gene_names: List[str] = []
            gene_names_lower: List[str] = []
            for row in reader:
                if not row:
                    continue
                gene = row[0].strip()
                if not gene:
                    continue
                gene_lower = gene.lower()
                gene_names.append(gene)
                gene_names_lower.append(gene_lower)
                values = row[1:]
                for idx, value in enumerate(values):
                    if idx >= len(cell_ids):
                        break
                    try:
                        val = float(value)
                    except ValueError:
                        val = 0.0
                    if val > 0:
                        expression[idx][gene_lower] = val
            return cell_ids, gene_names, gene_names_lower, expression

        raise ValueError(
            f"Unrecognised expression TSV format for {path}; "
            "expected first column to be cell_id or gene."
        )
