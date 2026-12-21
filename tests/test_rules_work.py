"""Approval and reuse scenarios using invented counts and times only."""
import json

import pytest

from trials.desk_cost import estimate
from trials.rules_work import economics, sensitivity


def batch(escaped=0, machine_s=5, fit_s=0):
    return estimate(reviews=3, caught=1, escaped=escaped, machine_s=machine_s, review_s=15,
                    correction_s=15, downstream_s=60, fix_rate=1, spoil_rate=0, fit_s=fit_s)


def test_charge_every_inspection_once_and_charge_setup_to_serial_time_only():
    before, after = batch(1), batch(0, 25)
    report = economics(before, after, 3, setup_s=20, batches=10)
    assert report == dict(
        proposals=3, batches=10, seconds_per_rule=60, approval_s=180, setup_s=20,
        baseline=dict(human_s=1200, serial_s=1250), treatment=dict(human_s=780, serial_s=1050),
        human_saved_s=420, serial_saved_s=200, ongoing_human_saved_s=60, ongoing_serial_saved_s=40,
        human_break_even=4, serial_break_even=6,
    )
    assert json.loads(json.dumps(report, allow_nan=False)) == report
    for metric in ("human", "serial"):
        n = report[metric + "_break_even"]
        key = metric + "_saved_s"
        assert economics(before, after, 3, setup_s=20, batches=n-1)[key] == 0
        assert economics(before, after, 3, setup_s=20, batches=n)[key] > 0


def test_human_and_serial_payoffs_can_diverge_and_equal_is_never_cheaper():
    a = economics(batch(1), batch(machine_s=75), 0, setup_s=0)
    assert a["human_break_even"] == 1 and a["serial_break_even"] is None
    b = economics(batch(machine_s=75), batch(), 0, setup_s=71)
    assert b["human_break_even"] is None and b["serial_break_even"] == 2
    assert b["serial_saved_s"] == -1
    c = economics(batch(), batch(), 1, setup_s=0, seconds_per_rule=0)
    assert c["serial_break_even"] is c["human_break_even"] is None


def test_decimal_cost_equality_is_not_a_saving():
    report = economics(batch(machine_s=.3), batch(machine_s=.2), 0, setup_s=.3, batches=3)
    assert report["serial_saved_s"] == 0
    assert report["serial_break_even"] == 4


def test_scenarios_are_independent():
    before, after = batch(1), batch()
    reports = sensitivity(before, after, 2, setup_s=12)
    assert [(r["seconds_per_rule"], r["batches"]) for r in reports] == [
        (30, 1), (30, 10), (60, 1), (60, 10), (180, 1), (180, 10)]
    assert [r["human_saved_s"] for r in reports] == [0, 540, -60, 480, -300, 240]
    assert all(r["human_saved_s"] - r["serial_saved_s"] == 12 for r in reports)
    assert (before, after) == (batch(1), batch())


@pytest.mark.parametrize("override", [
    dict(proposals=-1), dict(proposals=True), dict(batches=.5), dict(batches=0), dict(setup_s=-1),
    dict(setup_s=float("nan")), dict(seconds_per_rule=float("inf")), dict(seconds_per_rule=True),
    dict(baseline=batch(fit_s=1)), dict(treatment=batch(fit_s=1)), dict(treatment=dict(batch(), serial_s=0)),
])
def test_invalid_inputs_cannot_hide_work(override):
    terms = dict(baseline=batch(), treatment=batch(), proposals=1, setup_s=1)
    with pytest.raises(ValueError):
        economics(**{**terms, **override})
