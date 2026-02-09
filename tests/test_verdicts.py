from neuroreplicatorx.core import verdicts


def test_infer_verdict_glial_dominance() -> None:
    result = verdicts.infer_verdict({"Astrocyte": 0.6, "Glu": 0.2})
    assert result.verdict_code == "no_support"


def test_infer_verdict_pallial_support() -> None:
    result = verdicts.infer_verdict({"Glu": 0.5, "PallialLike": 0.3, "GABA": 0.1})
    assert result.verdict_code == "pallial_like_supported"


def test_infer_verdict_inconclusive() -> None:
    result = verdicts.infer_verdict({"Glu": 0.2, "GABA": 0.2})
    assert result.verdict_code == "inconclusive"
