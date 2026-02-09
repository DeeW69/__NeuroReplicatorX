from __future__ import annotations

import logging
from typing import Dict, List, Sequence
from xml.etree import ElementTree as ET

import requests

LOGGER = logging.getLogger(__name__)

EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
ESEARCH_URL = f"{EUTILS_BASE}esearch.fcgi"
ESUMMARY_URL = f"{EUTILS_BASE}esummary.fcgi"


def search_geo(
    species: str,
    region: str,
    technologies: Sequence[str] | None = None,
    max_results: int = 5,
    timeout: int = 10,
) -> List[Dict[str, str]]:
    """Search GEO for datasets matching species/region keywords."""
    technologies = technologies or ["snRNA-seq", "scRNA-seq"]
    tech_term = " OR ".join(f'"{tech}"' for tech in technologies)
    query = f"{species}[Organism] AND {region} AND ({tech_term})"
    search_params = {"db": "gds", "term": query, "retmode": "xml", "retmax": max_results}
    try:
        search_resp = requests.get(ESEARCH_URL, params=search_params, timeout=timeout)
        search_resp.raise_for_status()
        search_root = ET.fromstring(search_resp.text)
        gse_ids = [elem.text for elem in search_root.findall(".//IdList/Id") if elem.text]
        if not gse_ids:
            return []

        summary_params = {"db": "gds", "id": ",".join(gse_ids), "retmode": "xml"}
        summary_resp = requests.get(ESUMMARY_URL, params=summary_params, timeout=timeout)
        summary_resp.raise_for_status()
        summary_root = ET.fromstring(summary_resp.text)
        candidates: List[Dict[str, str]] = []
        for docsum in summary_root.findall(".//DocSum"):
            item_map = {item.attrib.get("Name", ""): (item.text or "") for item in docsum.findall("Item")}
            accession = item_map.get("Accession") or item_map.get("GSE") or ""
            if not accession:
                continue
            title = item_map.get("title") or item_map.get("Title") or ""
            summary = item_map.get("summary") or item_map.get("Summary") or ""
            taxon = item_map.get("taxon") or item_map.get("Taxon") or species
            gds_type = item_map.get("gdsType") or item_map.get("gds_type") or ""
            sample_count = item_map.get("n_samples") or item_map.get("Samples") or item_map.get("sample_count") or ""
            region_hint = region if region.lower() in (title + " " + summary).lower() else ""
            result = {
                "accession": accession,
                "title": title.strip(),
                "species": taxon.strip() or species,
                "region_hint": region_hint,
                "technology": gds_type or "/".join(technologies),
                "approx_samples": sample_count,
            }
            candidates.append(result)
            if len(candidates) >= max_results:
                break
        return candidates
    except Exception as exc:  # pragma: no cover - defensive
        LOGGER.warning("GEO search failed for %s / %s: %s", species, region, exc)
        return []


def fetch_geo_metadata(accession: str, timeout: int = 10) -> Dict[str, str]:
    """Fetch minimal GEO metadata for a single accession."""
    params = {"db": "gds", "id": accession, "retmode": "xml"}
    try:
        resp = requests.get(ESUMMARY_URL, params=params, timeout=timeout)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)
        docsum = root.find(".//DocSum")
        if docsum is None:
            return {}
        item_map = {item.attrib.get("Name", ""): (item.text or "") for item in docsum.findall("Item")}
        return {
            "accession": accession,
            "species": item_map.get("taxon") or item_map.get("Taxon") or "",
            "region": item_map.get("title") or "",
            "technology": item_map.get("gdsType") or item_map.get("gds_type") or "",
        }
    except Exception as exc:  # pragma: no cover - defensive
        LOGGER.warning("Failed to fetch GEO metadata for %s: %s", accession, exc)
        return {}
