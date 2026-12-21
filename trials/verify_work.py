"""Label-blind news review orders and a separate, tag-based labor scenario.

Priority is an invented front-page assignment. All times and reviewer rates are
assumptions. A review may repair an error or introduce one.
"""
from __future__ import annotations

from collections.abc import Iterable
from math import isfinite
from numbers import Real
from types import SimpleNamespace

from trials.desk_cost import estimate
from trials.desk_data import PLAN
from trials.desk_scores import queue
from trials.wiki_data import fingerprint

PRIORITY_EXTRA = 720


def _ids(ids):
    values = list(ids)
    if any(type(i) is not int for i in values) or len(set(values)) != len(values):
        raise ValueError("Expected unique integer story IDs.")
    return values


def priority_ids(ids: Iterable[int]) -> set[int]:
    """Assign one fifth of this cohort independently of scores, tags and input order."""
    ranked = sorted(_ids(ids), key=lambda i: (fingerprint(["priority", i]), i))
    return set(ranked[:round(len(ranked) / 5)])


def _saved(risk, priority):
    """Expected labor without inspection minus expected labor with inspection, in seconds."""
    terms = PLAN["assumptions"]
    downstream = terms["downstream_s"] + (PRIORITY_EXTRA if priority else 0)
    fixed = risk * terms["fix_rate"]
    introduced = (1 - risk) * terms["spoil_rate"]
    return ((fixed - introduced) * downstream - (fixed + introduced) * terms["correction_s"]
            - terms["review_s"])


def orders(margins: dict[int, float], risks: dict[int, float], priority: set[int]) -> dict[str, list[int]]:
    """Return full orders before seeing any tags. A budget takes a prefix of each."""
    ids = _ids(margins)
    if margins.keys() != risks.keys() or not priority.issubset(margins):
        raise ValueError("Use the same story IDs for both scores and a subset for priority.")
    for scores in (margins, risks):
        if any(isinstance(x, bool) or not isinstance(x, Real) or not 0 <= x <= 1 for x in scores.values()):
            raise ValueError("Margins and risks must be numbers between zero and one.")
    return dict(mixed=queue({i: SimpleNamespace(margin=margins[i]) for i in ids}),
                gap=sorted(ids, key=lambda i: (margins[i], i)),
                risk=sorted(ids, key=lambda i: (-risks[i], i)),
                value=sorted(ids, key=lambda i: (-_saved(risks[i], i in priority), i)))


def cost(wrong: set[int], order: list[int], budget: int, priority: set[int], *, extra=0, **overrides) -> dict:
    """Score a frozen order. Charge extra seconds per residual priority error, including spoils."""
    ids = set(_ids(order))
    if not wrong.issubset(ids) or not priority.issubset(ids):
        raise ValueError("All errors and priority stories must appear in the order.")
    if type(budget) is not int or not 0 <= budget <= len(ids):
        raise ValueError("Budget must be a whole number between zero and the cohort size.")
    if type(extra) not in (float, int) or not isfinite(extra) or extra < 0:
        raise ValueError("Extra seconds must be finite and nonnegative.")

    reviewed = set(order[:budget])
    terms = {"machine_s": 0, **PLAN["assumptions"], **overrides}

    def scenario(group):
        reviewed_here = reviewed & group
        errors = wrong & group
        caught = len(errors & reviewed_here)
        return estimate(reviews=len(reviewed_here), caught=caught, escaped=len(errors)-caught, **terms)

    total, front = scenario(ids), scenario(priority)
    for key in ("reviews", "caught", "escaped", "unrepaired"):
        total["priority_" + key] = front[key]
    surcharge = extra * front["unrepaired"]
    for key in ("downstream_s", "human_s", "serial_s"):
        total[key] += surcharge
    return total
