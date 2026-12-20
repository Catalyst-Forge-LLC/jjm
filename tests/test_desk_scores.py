"""Audit joins, timing, spot checks and paired comparisons using invented decisions."""
import csv
import io

import pytest

from trials.desk_data import BUDGET, N, PLAN, SCHEDULE, fingerprint, order
from trials.desk_scores import Decision, audit, paired_csv, queue, scenario_cost, summarize


def fixture():
    manifest = dict(plan=PLAN, train_n=1000,
                    sample=[[i+1, "business", "2020-01-01", "x", None] for i in range(N)])
    data = dict(manifest=fingerprint(manifest), warm_ns=1, fits={k: dict(ns=10, fitted=800)
                for k in ("title", "context")}, runs=[])
    for rnd, methods in enumerate(SCHEDULE):
        for m in methods:
            rows = []
            for i in order(rnd):
                calls = int(m in "HE" or (m in "RL" and i % 2))
                primary = (0.69 if calls else 0.70) if m in "RL" else None
                choice = "health" if i < (3 if m == "L" else 6) else "business"
                rows.append([i+1, choice, calls, i/160, 0.70, primary, 100])
            data["runs"].append(dict(round=rnd, method=m, rows=rows, ns=1_000_000_000*(rnd+1)))
    return data, manifest


def test_fixed_budget_mixes_low_margins_with_upper_half_and_is_label_blind():
    rows = {i: Decision("technology", 0, i/120, 1, None, 10) for i in range(1, N+1)}
    ranked = queue(rows)
    assert len(set(ranked)) == len(ranked) == N
    assert ranked[:4]+ranked[5:9] == list(range(1, 9))
    assert ranked[4] > 53 and ranked[9] > 53
    assert ranked == queue({i: v._replace(choice="health") for i, v in reversed(rows.items())})


def test_all_rounds_and_cost_units():
    data, manifest = fixture()
    summary = summarize(data, manifest)
    costs = summary["detail"]["L"]["estimated"]
    assert costs["reviews"] == BUDGET and costs["caught"] == 3 and costs["escaped"] == 0
    assert costs["review_s"] == 150 and costs["machine_s"] == 2
    assert costs["serial_s"] == pytest.approx(costs["human_s"]+2)
    assert summary["contrasts"]["L-H"]["fixes"] == [4, 5, 6]
    assert summary["contrasts"]["L-H"]["human_saved_s"] > 0
    assert scenario_cost(summary["inputs"]["methods"]["L"], budget=0)["human_s"] == 3*180
    rows = list(csv.DictReader(io.StringIO(paired_csv(data, manifest))))
    assert len(rows) == N*18
    assert sum(int(row["review_rank"]) <= BUDGET for row in rows) == 18*BUDGET


@pytest.mark.parametrize("damage", ["identity", "missing", "ids", "score", "calls", "time", "guard", "weight"])
def test_auditor_rejects_damaged_or_partial_results(damage):
    data, manifest = fixture()
    run = data["runs"][2]
    if damage == "identity":
        manifest["sample"][0][1] = "health"
    elif damage == "missing":
        data["runs"].pop()
    elif damage == "ids":
        run["rows"].reverse()
    elif damage == "score":
        run["rows"][0][5] = None
    elif damage == "calls":
        run["rows"][0][2] ^= 1
    elif damage == "time":
        run["ns"] = 1
    elif damage == "guard":
        run["failure"] = "Server changed"
    else:
        run["rows"][0][3] = float("nan")
    with pytest.raises(ValueError):
        audit(data, manifest)
