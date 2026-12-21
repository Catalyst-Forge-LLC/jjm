"""Known mismatches are used only to score completed review orders."""
from types import SimpleNamespace

import pytest

from trials import verify_work
from trials.desk_cost import estimate
from trials.desk_data import PLAN
from trials.desk_scores import queue
from trials.verify_work import cost, orders, priority_ids
from trials.wiki_data import fingerprint


def test_priority_is_a_fixed_fifth_with_stable_ties(monkeypatch):
    ids = list(range(23, 0, -1))
    expected = sorted(ids, key=lambda i: fingerprint(["priority", i]))[:5]
    assert priority_ids(ids) == priority_ids(reversed(ids)) == set(expected)
    assert len(priority_ids(range(2))) == 0
    assert len(priority_ids(range(3))) == 1
    monkeypatch.setattr(verify_work, "fingerprint", lambda _: "tie")
    assert priority_ids(ids) == set(range(1, 6))


def test_full_orders_and_value_agree_with_expected_labor_including_spoils():
    margins = {i: (i % 4) / 10 for i in reversed(range(13))}
    risks = dict(enumerate([.4, .1, 0., 0., .4, .4, 1., 1., .09, .65, .5, .1, .3]))
    priority = {1, 2, 6}
    result = orders(margins, risks, priority)
    assert set(result) == {"mixed", "gap", "risk", "value"}
    assert result["mixed"] == queue({i: SimpleNamespace(margin=m) for i, m in margins.items()})
    assert result["gap"] == sorted(margins, key=lambda i: (margins[i], i))
    assert result["risk"] == sorted(margins, key=lambda i: (-risks[i], i))

    def savings(i):
        # Independently weight the two possible outcomes of inspecting one story.
        def labor(wrong, budget):
            return cost(wrong, [i], budget, priority & {i}, extra=720)["human_s"]
        return (risks[i] * (labor({i}, 0) - labor({i}, 1))
                + (1 - risks[i]) * (labor(set(), 0) - labor(set(), 1)))

    assert result["value"] == sorted(margins, key=lambda i: (-savings(i), i))
    assert result["value"].index(1) < result["value"].index(0)  # A lower risk can merit earlier review.
    assert result["value"].index(2) > result["value"].index(3)  # A spoil costs more on the front page.
    assert orders({}, {}, set()) == dict(mixed=[], gap=[], risk=[], value=[])


@pytest.mark.parametrize("budget", [0, 1, 3, 5])
@pytest.mark.parametrize("wrong", [set(), {10, 30, 50}, {10, 20, 30, 40, 50}])
def test_flat_cost_preserves_the_desk_estimate_at_every_boundary(budget, wrong):
    order = [10, 20, 30, 40, 50]
    result = cost(wrong, order, budget, {10, 20, 50}, machine_s=3, fit_s=5)
    caught = len(wrong.intersection(order[:budget]))
    expected = estimate(reviews=budget, caught=caught, escaped=len(wrong)-caught,
                        machine_s=3, fit_s=5, **PLAN["assumptions"])
    assert {k: result[k] for k in expected} == expected


def test_priority_surcharge_includes_skips_failed_fixes_and_new_errors_once():
    args = ({1, 3, 5}, [1, 2, 3, 4, 5, 6], 4, {1, 2, 5, 6})
    terms = dict(fix_rate=.5, spoil_rate=.25, machine_s=7, fit_s=2)
    flat = cost(*args, **terms)
    front = cost(*args, extra=720, **terms)
    assert (front["priority_reviews"], front["priority_caught"], front["priority_escaped"]) == (2, 1, 1)
    assert front["priority_unrepaired"] == 1 + .5 + .25
    assert front["unrepaired"] == 2.5
    for key in flat:
        extra = 720 * 1.75 if key in ("downstream_s", "human_s", "serial_s") else 0
        assert front[key] == flat[key] + extra
    assert cost(set(), [], 0, set(), extra=720)["serial_s"] == 0


def test_no_and_perfect_review_for_priority_only():
    args = dict(wrong={1, 2}, order=[1, 2, 3], priority={1, 2, 3}, extra=720)
    assert cost(**args, budget=0)["human_s"] == 2 * 900
    perfect = cost(**args, budget=3, fix_rate=1, spoil_rate=0)
    assert perfect["priority_unrepaired"] == 0
    assert perfect["human_s"] == 3 * 15 + 2 * 30


def test_inconsistent_inputs_cannot_quietly_reduce_the_cost():
    with pytest.raises(ValueError):
        priority_ids([1, 1])
    for risks in ({}, {1: -1}, {1: 1.01}, {1: float("nan")}, {1: True}):
        with pytest.raises(ValueError):
            orders({1: .4}, risks, set())
    with pytest.raises(ValueError):
        orders({1: .2}, {1: .8}, {2})
    for change in [dict(order=[1, 1]), dict(budget=True), dict(budget=2), dict(budget=-1),
                   dict(wrong={2}), dict(priority={2}), dict(extra=-1), dict(extra=float("inf"))]:
        with pytest.raises(ValueError):
            cost(**{**dict(wrong={1}, order=[1], budget=1, priority={1}), **change})
