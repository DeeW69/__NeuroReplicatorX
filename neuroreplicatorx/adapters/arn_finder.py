from __future__ import annotations

from typing import Dict, List


def find_transcripts(gene_symbols: List[str]) -> Dict[str, List[str]]:
    """Return mock transcript identifiers for requested genes."""
    return {symbol: [f"{symbol}_001"] for symbol in gene_symbols}
