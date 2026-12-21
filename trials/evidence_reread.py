"""Counterfactual reads from the audited first round. See evidence-reread-protocol.md."""
from __future__ import annotations

from math import ceil
from random import Random
from statistics import median

from trials.desk_cost import estimate
from trials.desk_scores import queue
from trials.evidence_data import BUDGET, PLAN, SCHEDULE

TRIALS = 5000
SEED = 20261220


def _random(ids, reads, title_hits, deltas):
    """Pair L and P on identical uniform subsets. Bounds describe random draws, not sampling error."""
    rng = Random(SEED)
    draws = {key: [] for key in deltas}
    for _ in range(TRIALS):
        opened = rng.sample(ids, reads)
        for key, delta in deltas.items():
            draws[key].append(title_hits + sum(delta[i] for i in opened))
    results = {}
    for key, values in draws.items():
        values.sort()
        bounds = [values[ceil(q * TRIALS) - 1] for q in (.025, .975)]
        hits = sum(values) / TRIALS
        results[key] = dict(hits=hits, accuracy=hits / len(ids), hits95=bounds,
                            accuracy95=[x / len(ids) for x in bounds])
    return results


def replay(data, labels, runs):
    """Apply the two opening orders to saved decisions. Inspect BUDGET rows even at equal-volume opening."""
    ids = sorted(labels)
    n = len(ids)
    timing = sorted((p for p in data["runs"] if p["method"] == "T"), key=lambda p: p["round"])
    if (n < BUDGET or [p["round"] for p in timing] != list(range(len(SCHEDULE)))
            or any("failure" in p or p.get("ns", 0) <= 0 for p in timing)
            or any(len(runs[k]) != len(timing) or any(r.keys() != labels.keys() for r in runs[k])
                   for k in "TLPA")):
        raise ValueError("Expected complete paired title, lead, passage and selective rounds.")

    title, small = runs["T"][0], runs["A"][0]
    by_margin = sorted(ids, key=lambda i: (title[i].margin, i))
    by_weight = sorted(ids, key=lambda i: (small[i].primary, i))
    selective = sum(bool(row.line) for row in small.values())
    missed = {i for i in ids if title[i].choice != labels[i]}
    deltas = {k: {i: int(i in missed) - int(runs[k][0][i].choice != labels[i]) for i in ids}
              for k in "LP"}

    def score(rows, reads=0, extra_calls=0):
        review = queue(rows)[:BUDGET]
        wrong = {i for i in ids if rows[i].choice != labels[i]}
        caught = len(wrong.intersection(review))
        labor = estimate(reviews=BUDGET, caught=caught, escaped=len(wrong)-caught, machine_s=0,
                         **PLAN["assumptions"])
        hits = n - len(wrong)
        return dict(hits=hits, accuracy=hits/n, calls=n+extra_calls, reads=reads,
                    fixes=len(missed-wrong), regressions=len(wrong-missed),
                    queued_errors=caught, human_s=labor["human_s"])

    baseline = score(title)
    budgets = {}
    for name, reads in (("review", BUDGET), ("selective", selective)):
        random = _random(ids, reads, baseline["hits"], deltas)
        budget = budgets[name] = dict(reads=reads)
        for k in "LP":
            alternatives = budget[k] = dict(random=random[k])
            for policy, order in (("jev", by_margin), ("small", by_weight)):
                opened = order[:reads]
                rows = dict(title)
                rows.update((i, runs[k][0][i]) for i in opened)
                # Only the JEV-first replay must ask the model a second time.
                result = score(rows, reads, reads if policy == "jev" else 0)
                if policy == "jev":
                    # T includes its own queue as a proxy. Keep rounds paired before taking the median.
                    paired = [(p["ns"] + sum(batch[i].elapsed_ns for i in opened)) / 1e9
                              for p, batch in zip(timing, runs[k], strict=True)]
                    machine = median(paired)
                    result.update(paired_s=paired, machine_s=machine, serial_s=machine+result["human_s"])
                alternatives[policy] = result
    return dict(n=n, review_budget=BUDGET, trials=TRIALS, title=baseline, budgets=budgets)
