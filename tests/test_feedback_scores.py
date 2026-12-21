import pytest

from trials import feedback_scores as s


def counts():
    row = dict.fromkeys(s.FIELDS, 0)
    row.update(n=50, correct=40, after=42, reviews=5, edits=2, residual=8, proposals=1,
               retired=1, review_fixes=2, ns=1_500_000_000)
    return row


def test_savings_include_proposal_and_review_of_withdrawals():
    one = counts()
    s.validate_counts(one)
    b = s.cost(one)
    assert b["serial_s"] == 1.5+75+60+8*180+60+30
    a = s.cost(dict(one, retired=0, review_fixes=3, after=43, edits=3, residual=7))
    diff = s.compare([a, a], [b, b])
    assert diff["post"]["mean"] == pytest.approx(2)
    assert diff["human_s"]["mean"] == 180
    assert diff["repair_sensitivity"]["60"] == 60
    assert s.block_means([one], 1)[0]["serial_s"] == b["serial_s"]


def test_paired_order_and_inconsistent_history():
    with pytest.raises(ValueError):
        s.validate_counts(dict(counts(), after=44))
    with pytest.raises(ValueError):
        s.compare([s.cost(counts())], [])
    assert s.interval(list(range(200))) == dict(mean=99.5, low=4, high=194, positive=199)
