from __future__ import annotations

from typing import Dict


def fetch_geo_metadata(accession: str) -> Dict[str, str]:
    """Return placeholder GEO metadata for future integration."""
    return {
        "accession": accession,
        "status": "stub",
    }
