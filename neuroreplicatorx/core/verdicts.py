from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

GLIAL_SIGNATURES = {"astrocyte", "oligodendrocyte", "microglia"}
PALLIAL_SIGNATURES = {"glu", "palliallike"}
SUBPALLIAL_SIGNATURES = {"gaba", "subpalliallike"}


@dataclass
class Verdict:
    verdict_code: str
    short_label: str
    scientific_interpretation: str
    score_totals: Dict[str, float]


def _totals_from_scores(scores: Dict[str, float]) -> Dict[str, float]:
    lowered = {name.lower(): value for name, value in scores.items()}
    glial_total = sum(lowered.get(sig, 0.0) for sig in GLIAL_SIGNATURES)
    pallial_total = sum(lowered.get(sig, 0.0) for sig in PALLIAL_SIGNATURES)
    subpallial_total = sum(lowered.get(sig, 0.0) for sig in SUBPALLIAL_SIGNATURES)
    return {
        "glial": round(glial_total, 3),
        "pallial_like": round(pallial_total, 3),
        "subpallial_like": round(subpallial_total, 3),
    }


def infer_verdict(scores: Dict[str, float]) -> Verdict:
    """Infer a conservative verdict from signature scores."""
    totals = _totals_from_scores(scores)
    glial = totals["glial"]
    pallial_like = totals["pallial_like"]
    subpallial_like = totals["subpallial_like"]

    if glial > pallial_like and glial > subpallial_like:
        interpretation = (
            "Glial-associated signatures sum to "
            f"{glial:.2f}, exceeding pallial ({pallial_like:.2f}) and "
            f"subpallial ({subpallial_like:.2f}) contributions. "
            "Current evidence therefore does not support conserved neuronal programs."
        )
        return Verdict(
            verdict_code="no_support",
            short_label="Glial dominance / no support",
            scientific_interpretation=interpretation,
            score_totals=totals,
        )

    if pallial_like > glial and pallial_like > subpallial_like:
        interpretation = (
            "Excitatory (Glu) and PallialLike markers reach "
            f"{pallial_like:.2f}, exceeding glial ({glial:.2f}) "
            f"and matching or surpassing subpallial ({subpallial_like:.2f}) signatures."
        )
        return Verdict(
            verdict_code="pallial_like_supported",
            short_label="Pallial-like program supported",
            scientific_interpretation=interpretation,
            score_totals=totals,
        )

    if subpallial_like > glial and subpallial_like > pallial_like:
        interpretation = (
            "GABA/SubpallialLike markers accumulate "
            f"{subpallial_like:.2f}, higher than glial ({glial:.2f}) "
            f"and pallial ({pallial_like:.2f}) signals, supporting a subpallial-like trend."
        )
        return Verdict(
            verdict_code="subpallial_like_supported",
            short_label="Subpallial-like program supported",
            scientific_interpretation=interpretation,
            score_totals=totals,
        )

    interpretation = (
        "Signature sums are balanced (glial "
        f"{glial:.2f}, pallial {pallial_like:.2f}, subpallial {subpallial_like:.2f}); "
        "no dominant program emerges under the predefined rules."
    )
    return Verdict(
        verdict_code="inconclusive",
        short_label="Inconclusive",
        scientific_interpretation=interpretation,
        score_totals=totals,
    )
