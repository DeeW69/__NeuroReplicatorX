from __future__ import annotations

from collections import Counter
from typing import Dict, List

from .verdicts import Verdict


def infer_consensus(verdicts: List[Verdict]) -> Dict[str, object]:
    if not verdicts:
        return {
            "consensus_code": "inconclusive",
            "confidence": "low",
            "justification": "No public datasets were evaluated.",
            "support": {},
        }

    codes = [verdict.verdict_code for verdict in verdicts]
    counts = Counter(codes)
    top_code, top_count = counts.most_common(1)[0]
    total = len(verdicts)

    if top_code == "no_support" and top_count >= max(1, total // 2 + 1):
        return {
            "consensus_code": "no_support",
            "confidence": "medium" if top_count == total else "low",
            "justification": "Most public datasets favour a glial/no-support verdict.",
            "support": counts,
        }

    if top_count >= 2:
        confidence = "high" if top_count == total else "medium"
        return {
            "consensus_code": top_code,
            "confidence": confidence,
            "justification": f"{top_count}/{total} datasets report {top_code}.",
            "support": counts,
        }

    return {
        "consensus_code": "inconclusive",
        "confidence": "low",
        "justification": "Public datasets are divergent; no consistent program detected.",
        "support": counts,
    }
