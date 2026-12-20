"""Recompute the desk tradeoff offline. Only the timed machine passes are measurements."""
from __future__ import annotations

import argparse
import csv
import io
import json
from math import ceil
from pathlib import Path
import random
from statistics import median
from typing import NamedTuple

from trials.desk_cost import break_even, estimate, sensitivity
from trials.desk_data import BUDGET, MANIFEST, N, PLAN, RESULTS, SCHEDULE, fingerprint, order
from trials.news_timing import BELOW, OPTIONS


class Decision(NamedTuple):
    choice: str
    calls: int
    margin: float
    top: float
    primary: float | None
    elapsed: int


def positive(n):
    return type(n) is int and n > 0


def weight(n):
    return type(n) in (float, int) and 0 <= n <= 1


def audit(data, manifest):
    if manifest["plan"] != PLAN or data["manifest"] != fingerprint(manifest):
        raise ValueError("Evidence fingerprint or settings changed")
    labels = {i: y for i, y, *_ in manifest["sample"]}
    if (len(labels) != N or len(manifest["sample"]) != N or
            any(not positive(i) or y not in OPTIONS for i, y in labels.items())):
        raise ValueError("Invalid sample")
    if not positive(data["warm_ns"]) or len(data["runs"]) != sum(map(len, SCHEDULE)):
        raise ValueError("Incomplete timing")
    for name in ("title", "context"):
        fit = data["fits"][name]
        if not positive(fit["ns"]) or not positive(fit["fitted"]) or fit["fitted"] > manifest["train_n"]:
            raise ValueError("Invalid fit")

    passes = iter(data["runs"])
    rounds = []
    ids = list(labels)
    for rnd, modes in enumerate(SCHEDULE):
        batch = {}
        for m in modes:
            run = next(passes)
            if ("failure" in run or type(run["round"]) is not int or (run["round"], run["method"]) != (rnd, m)
                    or not positive(run.get("ns")) or len(run["rows"]) != N):
                raise ValueError("Missing, failed or reordered pass")
            predictions = {}
            for idx, (i, *values) in zip(order(rnd), run["rows"], strict=True):
                row = Decision(*values)
                if type(i) is not int or ids[idx] != i or row.choice not in OPTIONS or not positive(row.elapsed):
                    raise ValueError("Invalid or misplaced decision")
                if not weight(row.margin) or not weight(row.top) or row.margin > row.top:
                    raise ValueError("Invalid normalized weight")
                if m in "RL":
                    if not weight(row.primary):
                        raise ValueError("Missing primary weight")
                    expected = int(row.primary < BELOW)
                    if not expected and row.primary != row.top:
                        raise ValueError("Invalid retained weight")
                else:
                    if row.primary is not None:
                        raise ValueError("Unexpected primary weight")
                    expected = int(m in "HE")
                if type(row.calls) is not int or row.calls != expected:
                    raise ValueError("Invalid call count")
                predictions[i] = row
            if sum(p.elapsed for p in predictions.values()) > run["ns"]:
                raise ValueError("Impossible serial timing")
            batch[m] = predictions
        rounds.append(batch)
    return labels, rounds


def queue(rows):
    """Two upper-half spot checks in each ten, selecting without replacement."""
    by_gap = sorted(rows, key=lambda uid: (rows[uid].margin, uid))
    upper = by_gap[len(by_gap)-len(rows)//2:]
    spot = sorted(upper, key=lambda uid: fingerprint(["spot", uid]))
    chosen = []
    used = set()
    for pos in range(1, len(rows)+1):
        candidates = spot if pos % 5 == 0 else by_gap
        pick = next((i for i in candidates if i not in used), None)
        if pick is None:
            pick = next(i for i in by_gap if i not in used)
        chosen.append(pick)
        used.add(pick)
    return chosen


def comparison(a, b, labels):
    fixes = [i for i, y in labels.items() if a[i].choice == y != b[i].choice]
    regressions = [i for i, y in labels.items() if a[i].choice != y == b[i].choice]
    delta = [int(a[i].choice == y) - int(b[i].choice == y) for i, y in labels.items()]
    rng = random.Random(20261220)
    sims = sorted(sum(rng.choices(delta, k=N)) * 100/N for _ in range(5000))
    return dict(fixes=fixes, regressions=regressions, change_pp=sum(delta)*100/N,
                paired95_pp=[sims[ceil(q*len(sims))-1] for q in (.025, .975)])


def scenario_cost(method, budget=BUDGET, **overrides):
    caught = sum(method["review_errors"][:budget])
    return estimate(reviews=budget, caught=caught, escaped=method["wrong"]-caught,
                    machine_s=method["machine_s"], **{**PLAN["assumptions"], **overrides})


def summarize(data, manifest):
    labels, rounds = audit(data, manifest)
    first = rounds[0]
    methods, detail = {}, {}
    for m, rows in first.items():
        runs = [b[m] for b in rounds]
        times = [p["ns"]/1e9 for p in data["runs"] if p["method"] == m]
        wrong = {uid for uid, y in labels.items() if rows[uid].choice != y}
        by_gap = sorted(rows, key=lambda i: (rows[i].margin, i))
        disagree = sorted(by_gap, key=lambda i: first["S"][i].choice == first["C"][i].choice)
        fit = data["fits"]["title" if m in "SR" else "context"]["ns"]/1e9 if m not in "HE" else 0
        methods[m] = dict(machine_s=median(times), fit_s=fit, wrong=len(wrong),
                          calls=sum(row.calls for row in rows.values()),
                          review_errors=[int(i in wrong) for i in queue(rows)])
        base = scenario_cost(methods[m])
        latencies = sorted(p.elapsed for batch in runs for p in batch.values())
        detail[m] = dict(times=times, p95_ms=latencies[ceil(.95*len(latencies))-1]/1e6,
                         calls=[sum(p.calls for p in b.values()) for b in runs],
                         correct=[sum(b[i].choice == y for i, y in labels.items()) for b in runs],
                         changed=sum(len({b[i].choice for b in runs}) != 1 for i in labels),
                         in_review=[sum(b[i].choice != labels[i] for i in queue(b)[:BUDGET]) for b in runs],
                         gap=sum(i in wrong for i in by_gap[:BUDGET]),
                         disagreement=sum(i in wrong for i in disagree[:BUDGET]), random=BUDGET*len(wrong)/N,
                         estimated=base, no_review=scenario_cost(methods[m], 0),
                         perfect=scenario_cost(methods[m], fix_rate=1, spoil_rate=0))
    contrasts = {}
    for m, ref in ("LH", "RH", "LR", "EH", "CS", "LE"):
        a, b = detail[m]["estimated"], detail[ref]["estimated"]
        contrasts[m+"-"+ref] = dict(**comparison(first[m], first[ref], labels),
                                    human_saved_s=b["human_s"]-a["human_s"],
                                    serial_saved_s=b["serial_s"]-a["serial_s"],
                                    human_break_even=break_even(a, b), serial_break_even=break_even(a, b, serial=True),
                                    serial_costs=sensitivity(a, b, [0, 30, 60, 180, 600], serial=True))
    return dict(inputs=dict(n=N, methods=methods), detail=detail, contrasts=contrasts,
                assumed=PLAN["assumptions"], review_budget=BUDGET)


def paired_csv(data, manifest):
    labels, rounds = audit(data, manifest)
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["archive_row", "tag", "round", "method", "choice", "jev_calls", "margin",
                     "top_weight", "primary_weight", "review_rank", "elapsed_ns"])
    for n, batch in enumerate(rounds, 1):
        for m, rows in batch.items():
            ranks = {uid: k for k, uid in enumerate(queue(rows), 1)}
            for i, y in labels.items():
                p = rows[i]
                writer.writerow([i, y, n, m, p.choice, p.calls, p.margin, p.top, p.primary, ranks[i], p.elapsed])
    return buf.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, nargs="?", default=RESULTS)
    parser.add_argument("--calculator", type=Path)
    parser.add_argument("--csv", type=Path)
    args = parser.parse_args()
    data = json.loads(args.results.read_bytes())
    manifest = json.loads(MANIFEST.read_bytes())
    summary = summarize(data, manifest)
    if args.calculator:
        from trials.desk_calculator import write_calculator
        write_calculator(args.calculator, summary["inputs"])
    if args.csv:
        with args.csv.open("x", encoding="utf8", newline="") as f:
            f.write(paired_csv(data, manifest))
    print(json.dumps(summary, indent=2, allow_nan=False))
