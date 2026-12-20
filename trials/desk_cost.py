"""Offline scenarios for human review. All rates and unit times are caller assumptions."""
from __future__ import annotations

from math import isclose, isfinite


def _check_seconds(value):
    if type(value) not in (float, int) or not isfinite(value) or value < 0:
        raise ValueError("Expected finite, nonnegative seconds")


def estimate(*, reviews, caught, escaped, machine_s, review_s, correction_s, downstream_s,
             fix_rate, spoil_rate, fit_s=0):
    """Estimate one batch. The three human unit times become totals in the result.

    'caught' counts incorrect decisions inside the queue before review. 'escaped'
    counts those outside it. A reviewer successfully detects and fixes a fraction
    fix_rate of queued errors and spoils a fraction spoil_rate of correct reviews.
    Each change takes correction_s, even when it introduces an error. Every error
    still present after review then incurs downstream_s of expected repair work.

    Pass the measured batch duration as machine_s and any fit time charged to this
    batch as fit_s. Serial time assumes all work happens consecutively.
    """
    if any(type(n) is not int or n < 0 for n in (reviews, caught, escaped)) or caught > reviews:
        raise ValueError("Invalid review queue or error counts")
    for rate in (fix_rate, spoil_rate):
        if type(rate) not in (int, float) or not 0 <= rate <= 1:
            raise ValueError("Expected a rate between 0 and 1")
    for seconds in (machine_s, fit_s, review_s, correction_s, downstream_s):
        _check_seconds(seconds)

    fixed = caught * fix_rate
    introduced = (reviews - caught) * spoil_rate
    unrepaired = escaped + (caught - fixed) + introduced
    review = reviews * review_s
    correction = (fixed + introduced) * correction_s
    downstream = unrepaired * downstream_s
    human = review + correction + downstream
    return dict(reviews=reviews, caught=caught, escaped=escaped, fixed=fixed, introduced=introduced,
                unrepaired=unrepaired, review_s=review, correction_s=correction, downstream_s=downstream,
                human_s=human, machine_s=machine_s, fit_s=fit_s, serial_s=human + machine_s + fit_s)


def _base(policy, serial):
    elapsed = policy["review_s"] + policy["correction_s"]
    if serial:
        elapsed += policy["machine_s"] + policy["fit_s"]
    return elapsed


def break_even(a, b, *, serial=False):
    """Return seconds per remaining error for equal time, or None if no unique nonnegative crossing."""
    if isclose(a["unrepaired"], b["unrepaired"], rel_tol=1e-14):
        return None
    seconds = (_base(b, serial) - _base(a, serial)) / (a["unrepaired"] - b["unrepaired"])
    return max(0, seconds) if seconds >= 0 else None


def sensitivity(a, b, values, *, serial=False):
    """Vary seconds per remaining error for both policies. Positive delta means A takes longer."""
    base_a, base_b = _base(a, serial), _base(b, serial)
    results = []
    for seconds in values:
        _check_seconds(seconds)
        a_s = base_a + a["unrepaired"] * seconds
        b_s = base_b + b["unrepaired"] * seconds
        results.append(dict(downstream_s=seconds, a_s=a_s, b_s=b_s, delta_s=a_s - b_s))
    return results
