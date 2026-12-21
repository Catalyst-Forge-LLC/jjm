"""Paired descriptive intervals conditional on these decisions and review queues.

A story keeps its review status whenever it is sampled. Review counts can therefore
vary across draws. Nothing is refitted, reranked or inferred about future workloads.
"""
from __future__ import annotations

from math import ceil, fsum
from random import Random

from trials.verify_work import cost

DRAWS = 5000
SEED = 20261220


def paired(labels, choices_a, order_a, choices_b, order_b, priority, budget, *, extra=0):
    """Return A's advantage over B in percentage points and modeled human seconds.

    Reviewed accuracy includes expected repairs and spoils during inspection, before
    later repair. Human work includes that later repair and excludes machine time.
    """
    n = len(labels)
    if not n or type(budget) is not int or not 0 <= budget <= n or not priority.issubset(labels):
        raise ValueError("Expected a nonempty cohort, a valid review budget and known priority IDs.")
    for choices, order in ((choices_a, order_a), (choices_b, order_b)):
        if choices.keys() != labels.keys() or len(order) != n or set(order) != labels.keys():
            raise ValueError("Decisions and review orders must cover the same stories exactly once.")

    def losses(choices, order):
        reviewed = set(order[:budget])
        for i in sorted(labels):
            wrong = choices[i] != labels[i]
            row = cost({i} if wrong else set(), [i], int(i in reviewed), priority & {i}, extra=extra)
            yield int(wrong), row["unrepaired"], row["human_s"]

    # B's losses minus A's, paired before sampling. Each draw shares all three outcomes.
    a, b = losses(choices_a, order_a), losses(choices_b, order_b)
    differences = [(y[0]-x[0], y[1]-x[1], y[2]-x[2]) for x, y in zip(a, b, strict=True)]
    rng = Random(SEED)
    totals = []
    for _ in range(DRAWS):
        sample = rng.choices(differences, k=n)
        totals.append(tuple(map(fsum, zip(*sample))))

    result = {}
    for j, key in enumerate(("raw_pp", "reviewed_pp", "human_saved_s")):
        scale = 100/n if j < 2 else 1
        values = sorted(draw[j] for draw in totals)
        result[key] = dict(estimate=fsum(row[j] for row in differences) * scale,
                           interval=[values[ceil(q*DRAWS)-1] * scale for q in (.025, .975)])
    return result
