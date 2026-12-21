"""Synthetic paired rounds. No archive or model is needed."""
import copy
import json
from math import ceil
from random import Random

import pytest

from trials import evidence_reread
from trials.desk_cost import estimate
from trials.desk_scores import queue
from trials.evidence_data import BUDGET, PLAN
from trials.evidence_run import Decision


def fixture():
    labels = {i: "health" for i in range(20, 0, -1)}
    misses = dict(T={1, 4, 18, 19, 20}, L={2, 19}, P={1, 2, 12, 18}, A=set())

    def row(i, k, rnd):
        # A tie straddles the opening boundary. Later rounds deliberately disagree.
        margin = (max(i, 4) if k == "T" and not rnd else 21-i) / 50
        choice = "business" if (i in misses[k]) != bool(rnd) else "health"
        primary = .99 - i / 60 if k == "A" else None
        line = int(k in "LP" or (k == "A" and i >= 18))
        seconds = [5, 1, 2][rnd] if i <= 3 else 10
        ns = seconds * (10**9 if k == "L" else 10**8) if k in "LP" else 10**6
        return Decision(i, choice, margin, .6, 1, None, None, primary, None, line, [], 1, ns)

    runs = {k: [{i: row(i, k, rnd) for i in labels} for rnd in range(3)] for k in misses}
    data = dict(runs=[dict(round=rnd, method="T", ns=[1, 4, 20][rnd] * 10**9) for rnd in [2, 1, 0]])
    return data, labels, runs


def test_equal_volume_changes_both_ways_and_pays_for_all_rereads():
    data, labels, runs = fixture()
    before = copy.deepcopy((data, labels, runs))
    report = evidence_reread.replay(data, labels, runs)
    assert (data, labels, runs) == before
    assert json.loads(json.dumps(report, allow_nan=False)) == report
    assert report["title"]["hits"] == 15
    small_budget, review = report["budgets"]["selective"], report["budgets"]["review"]
    assert (small_budget["reads"], review["reads"]) == (3, BUDGET)
    lead = small_budget["L"]
    jev, small = lead["jev"], lead["small"]
    assert (jev["calls"], jev["reads"], jev["hits"], jev["fixes"], jev["regressions"]) == (23, 3, 15, 1, 1)
    assert (small["calls"], small["reads"], small["hits"], small["fixes"], small["regressions"]) == (20, 3, 17, 2, 0)
    assert "serial_s" not in small and "machine_s" not in small
    # Median of paired sums differs from adding the separate medians.
    assert jev["paired_s"] == [16, 7, 26] and jev["machine_s"] == 16
    assert jev["serial_s"] == pytest.approx(16 + jev["human_s"])
    assert small_budget["P"]["jev"]["paired_s"] == [2.5, 4.3, 20.6]
    assert small_budget["P"]["jev"]["hits"] == 14
    assert review["L"]["jev"]["hits"] == 16 and review["P"]["jev"]["hits"] == 14
    assert review["P"]["jev"]["calls"] == 20 + BUDGET

    # Even when only three articles are opened, inspect 16 final decisions with updated margins.
    for k in "LP":
        rows = dict(runs["T"][0])
        rows.update({i: runs[k][0][i] for i in (1, 2, 3)})
        wrong = {i for i in rows if rows[i].choice != labels[i]}
        caught = len(wrong.intersection(queue(rows)[:BUDGET]))
        if k == "P":
            assert caught != len(wrong.intersection(queue(runs["T"][0])[:BUDGET]))
        result = small_budget[k]["jev"]
        assert caught == result["queued_errors"]
        expected = estimate(reviews=BUDGET, caught=caught, escaped=len(wrong)-caught, machine_s=0,
                            **PLAN["assumptions"])
        assert result["human_s"] == expected["human_s"]


def test_paired_seeded_random_openings_match_direct_substitution_at_both_budgets():
    data, labels, runs = fixture()
    report = evidence_reread.replay(data, labels, runs)
    assert report["trials"] == 5000
    for budget in report["budgets"].values():
        rng = Random(20261220)
        counts = {"L": [], "P": []}
        for _ in range(5000):
            opened = set(rng.sample(sorted(labels), budget["reads"]))
            for k in counts:
                counts[k].append(sum(runs[k if i in opened else "T"][0][i].choice == label
                                     for i, label in labels.items()))
        for k, hits in counts.items():
            actual = budget[k]["random"]
            assert actual["hits"] == sum(hits) / 5000
            assert actual["accuracy"] == actual["hits"] / len(labels)
            bounds = [sorted(hits)[ceil(q * 5000)-1] for q in (.025, .975)]
            assert actual["hits95"] == bounds
            assert actual["accuracy95"] == [x / len(labels) for x in bounds]


def test_replay_refuses_unpaired_rounds_or_missing_items():
    data, labels, runs = fixture()
    data["runs"][0]["round"] = 1
    with pytest.raises(ValueError, match="paired"):
        evidence_reread.replay(data, labels, runs)
    data, labels, runs = fixture()
    del runs["L"][2][1]
    with pytest.raises(ValueError, match="paired"):
        evidence_reread.replay(data, labels, runs)
