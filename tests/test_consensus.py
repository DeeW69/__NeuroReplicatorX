from neuroreplicatorx.core import consensus, verdicts


def make_verdict(code: str) -> verdicts.Verdict:
    return verdicts.Verdict(
        verdict_code=code,
        short_label=code,
        scientific_interpretation="",
        score_totals={"glial": 0, "pallial_like": 0, "subpallial_like": 0},
    )


def test_consensus_supported():
    verdict_list = [make_verdict("pallial_like_supported"), make_verdict("pallial_like_supported"), make_verdict("inconclusive")]
    result = consensus.infer_consensus(verdict_list)
    assert result["consensus_code"] == "pallial_like_supported"
    assert result["confidence"] == "medium"


def test_consensus_no_support():
    verdict_list = [make_verdict("no_support"), make_verdict("no_support"), make_verdict("pallial_like_supported")]
    result = consensus.infer_consensus(verdict_list)
    assert result["consensus_code"] == "no_support"


def test_consensus_inconclusive():
    verdict_list = [make_verdict("pallial_like_supported"), make_verdict("subpallial_like_supported")]
    result = consensus.infer_consensus(verdict_list)
    assert result["consensus_code"] == "inconclusive"
