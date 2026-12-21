"""Amortize one round of human approval and machine discovery over repeated batches.

Inputs are per-batch desk_cost.estimate results before fit charges. All proposed
rules take inspection time, including those rejected. These are modeled costs.
"""
from __future__ import annotations

from fractions import Fraction
from math import isfinite


def _seconds(value):
    if type(value) not in (int, float) or not isfinite(value) or value < 0:
        raise ValueError("Expected finite, nonnegative seconds.")
    # Preserve decimal equality at break-even, even when subtracting near-equal times.
    return Fraction(str(value))


def _times(batch):
    if _seconds(batch["fit_s"]) != 0:
        raise ValueError("Use per-batch costs with fit_s=0 and charge incremental discovery once.")
    human, serial = _seconds(batch["human_s"]), _seconds(batch["serial_s"])
    if serial < human:
        raise ValueError("Serial time must include all human time.")
    return human, serial


def _first_saving(upfront, rate):
    return upfront // rate + 1 if rate > 0 else None


def economics(baseline, treatment, proposals, *, setup_s, batches=1, seconds_per_rule=60):
    """Positive savings favor treatment. Break-even is the first strictly cheaper batch count."""
    if type(proposals) is not int or proposals < 0 or type(batches) is not int or batches < 1:
        raise ValueError("Use a nonnegative whole proposal count and a positive whole batch count.")
    approval = proposals * _seconds(seconds_per_rule)
    setup = _seconds(setup_s)
    before_h, before_s = _times(baseline)
    after_h, after_s = _times(treatment)
    human_rate, serial_rate = before_h - after_h, before_s - after_s
    return dict(
        batches=batches, proposals=proposals, seconds_per_rule=seconds_per_rule,
        approval_s=float(approval), setup_s=setup_s,
        baseline=dict(human_s=float(batches * before_h), serial_s=float(batches * before_s)),
        treatment=dict(human_s=float(batches * after_h + approval),
                       serial_s=float(batches * after_s + approval + setup)),
        human_saved_s=float(batches * human_rate - approval),
        serial_saved_s=float(batches * serial_rate - approval - setup),
        ongoing_human_saved_s=float(human_rate), ongoing_serial_saved_s=float(serial_rate),
        human_break_even=_first_saving(approval, human_rate),
        serial_break_even=_first_saving(approval + setup, serial_rate),
    )


def sensitivity(baseline, treatment, proposals, *, setup_s):
    """Six independent scenarios, varying inspection time and subsequent reuse."""
    return [economics(baseline, treatment, proposals, setup_s=setup_s, batches=n, seconds_per_rule=seconds)
            for seconds in (30, 60, 180) for n in (1, 10)]
