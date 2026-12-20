"""Deterministic review scenarios using invented counts, rates and seconds."""
import pytest

from trials.desk_cost import break_even, estimate, sensitivity


def policy(**overrides):
    args = dict(reviews=20, caught=8, escaped=7, machine_s=11, fit_s=3, review_s=2,
                correction_s=5, downstream_s=10, fix_rate=0.75, spoil_rate=0.25)
    return estimate(**{**args, **overrides})


def test_edits_and_downstream_repairs_include_reviewer_mistakes():
    result = policy()
    assert result == dict(reviews=20, caught=8, escaped=7, fixed=6, introduced=3, unrepaired=12,
                          review_s=40, correction_s=45, downstream_s=120,
                          human_s=205, machine_s=11, fit_s=3, serial_s=219)
    partial = policy(reviews=2, caught=1, escaped=0)
    assert partial["unrepaired"] == 0.5
    assert partial["correction_s"] == 5
    assert partial["downstream_s"] == 5


def test_no_review_perfect_review_and_harmful_review():
    none = policy(reviews=0, caught=0, escaped=15)
    assert none["human_s"] == 150
    assert none["unrepaired"] == 15
    perfect = policy(fix_rate=1, spoil_rate=0)
    assert perfect["unrepaired"] == 7
    assert perfect["human_s"] == 40 + 40 + 70
    wrong = policy(fix_rate=0, spoil_rate=1)
    assert wrong["unrepaired"] == 27
    assert wrong["human_s"] == 40 + 60 + 270


def test_crossing_and_sensitivity_charge_machine_and_fit_only_in_serial_time():
    a = policy(reviews=0, caught=0, escaped=4, machine_s=3, fit_s=0)
    b = policy(reviews=5, caught=2, escaped=2, machine_s=5, fit_s=2,
               fix_rate=1, spoil_rate=0, correction_s=0)
    assert break_even(a, b) == break_even(b, a) == 5
    assert break_even(a, b, serial=True) == 7
    assert sensitivity(a, b, [0, 5, 10]) == [
        dict(downstream_s=0, a_s=0, b_s=10, delta_s=-10),
        dict(downstream_s=5, a_s=20, b_s=20, delta_s=0),
        dict(downstream_s=10, a_s=a["human_s"], b_s=b["human_s"], delta_s=10),
    ]
    assert sensitivity(a, b, [7], serial=True) == [dict(downstream_s=7, a_s=31, b_s=31, delta_s=0)]


def test_no_crossing_and_zero_crossing_are_distinct():
    a = policy()
    assert break_even(a, a) is None
    assert break_even(a, policy(review_s=1)) is None
    assert break_even(a, policy(review_s=1, escaped=5)) is None
    assert break_even(a, policy(escaped=5)) == 0
    with pytest.raises(ValueError):
        sensitivity(a, a, [-1])


@pytest.mark.parametrize("key,value", [
    ("reviews", True), ("caught", 21), ("escaped", -1), ("caught", 0.5),
    ("machine_s", -0.1), ("fit_s", float("nan")), ("downstream_s", float("inf")),
    ("review_s", "60"), ("correction_s", -1), ("fix_rate", 1.01),
    ("spoil_rate", -0.01), ("spoil_rate", float("nan")),
])
def test_rejects_impossible_counts_rates_and_times(key, value):
    with pytest.raises(ValueError):
        policy(**{key: value})
