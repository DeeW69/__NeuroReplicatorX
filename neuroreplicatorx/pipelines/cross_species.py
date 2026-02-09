from __future__ import annotations

from typing import Dict, Iterable, Tuple


def map_orthologs(species_a: str, species_b: str, genes: Iterable[str]) -> Tuple[Dict[str, str], Dict[str, object]]:
    """Stub identity mapping used until external ortholog resources are wired."""
    mapping = {gene: gene for gene in genes}
    metrics = {
        "source_species": species_a,
        "target_species": species_b,
        "mapped_genes": len(mapping),
    }
    return mapping, metrics
