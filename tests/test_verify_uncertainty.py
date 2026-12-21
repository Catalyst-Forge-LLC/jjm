"""Invented choices and fixed inspection queues, independent of any test outcomes."""
import json
from math import ceil
from random import Random

import pytest

from trials.verify_uncertainty import paired
from trials.verify_work import cost

LABELS = {i: "sports" for i in range(9, 0, -1)}
A = {i: "sports" if i % 3 else "crime" for i in LABELS}
B = {i: "sports" if i % 2 else "politics" for i in LABELS}
UP, DOWN = sorted(LABELS), list(LABELS)
PRIORITY = {2, 6}


@pytest.mark.parametrize("extra", [0, 720])
@pytest.mark.parametrize("budget", [0, 3, len(LABELS)])
def test_point_estimates_match_the_full_cost_model(extra, budget):
    wrong_a = {i for i in A if A[i] != LABELS[i]}
    wrong_b = {i for i in B if B[i] != LABELS[i]}
    a = cost(wrong_a, UP, budget, PRIORITY, extra=extra)
    b = cost(wrong_b, DOWN, budget, PRIORITY, extra=extra)
    result = paired(LABELS, A, UP, B, DOWN, PRIORITY, budget, extra=extra)
    assert json.loads(json.dumps(result, allow_nan=False)) == result
    assert result["raw_pp"]["estimate"] == pytest.approx((len(wrong_b) - len(wrong_a)) * 100 / len(A))
    assert result["reviewed_pp"]["estimate"] == pytest.approx((b["unrepaired"] - a["unrepaired"]) * 100 / len(A))
    assert result["human_saved_s"]["estimate"] == pytest.approx(b["human_s"] - a["human_s"])


def test_repeated_draws_keep_each_story_in_its_original_queue():
    # A inspects the wrong priority item. B risks spoiling the correct ordinary one.
    tags = {1: "sports", 2: "crime"}
    choices = {1: "crime", 2: "crime"}
    result = paired(tags, choices, [1, 2], choices, [2, 1], {1}, 1, extra=720)
    assert result["raw_pp"] == {"estimate": 0, "interval": [0, 0]}
    assert result["reviewed_pp"]["estimate"] == pytest.approx(41)
    assert result["reviewed_pp"]["interval"] == pytest.approx([2, 80])
    # Two copies of the same story give two copies of its contribution, even at budget one.
    assert result["human_saved_s"]["estimate"] == pytest.approx(681 + 19.2)
    assert result["human_saved_s"]["interval"] == pytest.approx([2 * 19.2, 2 * 681])


def test_nearest_rank_bounds_keep_the_same_seeded_pairs_across_measures():
    result = paired(LABELS, A, UP, B, DOWN, PRIORITY, 0, extra=720)
    rng = Random(20261220)
    changes, seconds = [], []
    for _ in range(5000):
        draw = rng.choices(sorted(LABELS), k=len(LABELS))
        delta = [int(A[i] == LABELS[i]) - int(B[i] == LABELS[i]) for i in draw]
        changes.append(sum(delta) * 100 / len(draw))
        seconds.append(sum(change * (900 if i in PRIORITY else 180) for change, i in zip(delta, draw)))
    for metric, values in (("raw_pp", changes), ("reviewed_pp", changes), ("human_saved_s", seconds)):
        values.sort()
        expected = [values[ceil(q * 5000)-1] for q in (.025, .975)]
        assert result[metric]["interval"] == pytest.approx(expected)


def test_identical_inputs_cancel_and_incomplete_comparisons_fail():
    same = paired(LABELS, A, UP, A, UP, PRIORITY, 3, extra=720)
    assert all(v == {"estimate": 0, "interval": [0, 0]} for v in same.values())
    for labels, choices, order, priority, budget in [
        ({}, {}, [], set(), 0), (LABELS, {1: "sports"}, DOWN, PRIORITY, 0),
        (LABELS, A, [1] * len(A), PRIORITY, 2), (LABELS, A, DOWN, {99}, 2),
        (LABELS, A, DOWN, PRIORITY, True), (LABELS, A, DOWN, PRIORITY, len(A)+1),
    ]:
        with pytest.raises(ValueError):
            paired(labels, choices, order, B, UP, priority, budget)
