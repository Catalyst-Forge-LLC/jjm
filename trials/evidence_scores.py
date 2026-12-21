"""Reproduce the evidence study from its decision log without the archive or a model server."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from math import ceil
from pathlib import Path
import random
from statistics import median

from trials.desk_cost import break_even, sensitivity
from trials.desk_scores import queue, scenario_cost
from trials.evidence_audit import audit, paired_csv
from trials.evidence_data import BUDGET, MANIFEST, N, PLAN, RESULTS
from trials.evidence_reread import replay

# Rebuild with trials.evidence_overlap. All records stay in the primary analysis.
OVERLAP = {19024, 19085, 19123, 19223, 19224}
SEED = 20261220
DRAWS = 5000


def compare_choices(a, b, labels):
    gains = [i for i, y in labels.items() if a[i].choice == y != b[i].choice]
    losses = [i for i, y in labels.items() if b[i].choice == y != a[i].choice]
    n = len(labels)
    # Each draw keeps both answers from the same story together.
    delta = [int(a[i].choice == y)-int(b[i].choice == y) for i, y in labels.items()]
    rng = random.Random(SEED)
    diffs = sorted(sum(rng.choices(delta, k=n))*100/n for _ in range(DRAWS))
    return dict(gains=gains, losses=losses, change_pp=sum(delta)*100/n,
                paired95_pp=[diffs[ceil(p*DRAWS)-1] for p in (.025, .975)])


def reading(opened, title, rich, labels):
    """What did more text change, including opportunities when no text was requested?"""
    fixes = {i for i, y in labels.items() if rich[i].choice == y != title[i].choice}
    harms = {i for i, y in labels.items() if title[i].choice == y != rich[i].choice}
    hits = sum(title[i].choice == y for i, y in labels.items())
    return dict(opened=len(opened), skipped=len(labels)-len(opened),
                recovered=sorted(opened & fixes), introduced=sorted(opened & harms),
                forgone=sorted(fixes-opened), avoided=sorted(harms-opened),
                title_errors_open=sum(title[i].choice != labels[i] for i in opened),
                title_errors_skipped=sum(title[i].choice != labels[i] for i in labels.keys()-opened),
                ideal_correct=hits+len(fixes))


def same_input(runs):
    """Is JEV stable when the same source line is submitted multiple times?"""
    answers = defaultdict(set)
    counts = Counter()
    for batches in runs.values():
        for rows in batches:
            for i, r in rows.items():
                if r.calls:
                    answers[i, r.line].add(r.choice)
                    counts[i, r.line] += 1
    return dict(repeated_inputs=sum(v > 1 for v in counts.values()),
                unstable=sorted([i, line] for (i, line), values in answers.items() if len(values) > 1))


def method_stats(m, batches, labels, data, budget):
    first = batches[0]
    passes = [p for p in data["runs"] if p["method"] == m]
    times = [p["ns"]/1e9 for p in passes]
    wrong = {i for i, y in labels.items() if first[i].choice != y}
    flags = [int(i in wrong) for i in queue(first)]
    fitted = data["fits"]
    fit = fitted["cpu"]["ns"] if m in "APFR" else 0
    if m in "APR":
        fit += fitted["passage"]["ns"]
    row = dict(machine_s=median(times), fit_s=fit/1e9, wrong=len(wrong),
               calls=sum(r.calls for r in first.values()), reads=sum(bool(r.line) for r in first.values()),
               review_errors=flags)
    cost = scenario_cost(row, budget)
    errors = [sum(batch[i].choice != labels[i] for i in queue(batch)[:budget]) for batch in batches]
    changed = [i for i in labels if len({b[i].choice for b in batches}) > 1]
    elapsed = sorted(r.elapsed_ns for batch in batches for r in batch.values())
    details = dict(times=times, p95_ms=elapsed[ceil(.95*len(elapsed))-1]/1e6,
                   selection_s=[sum(r.selection_ns for r in b.values())/1e9 for b in batches],
                   queue_s=[p["queue_ns"]/1e9 for p in passes],
                   correct=[sum(b[i].choice == y for i, y in labels.items()) for b in batches],
                   queued=errors, changed=changed, estimated=cost,
                   all_round_human_s=[], no_review=scenario_cost(row, 0),
                   perfect=scenario_cost(row, budget, fix_rate=1, spoil_rate=0),
                   charged_fit=scenario_cost(row, budget, fit_s=row["fit_s"]),
                   outside=sorted(wrong-set(queue(first)[:budget])),
                   matches_without_overlap=sum(first[i].choice == y for i, y in labels.items() if i not in OVERLAP),
                   errors_by_tag=dict(Counter(labels[i] for i in wrong)))
    for b in batches:
        order = queue(b)
        bits = [int(b[i].choice != labels[i]) for i in order]
        scenario = dict(row, wrong=sum(bits), review_errors=bits)
        details["all_round_human_s"].append(scenario_cost(scenario, budget)["human_s"])
    return row, details


def contrast(a, b, first, labels, methods, details):
    left, right = details[a]["estimated"], details[b]["estimated"]
    time_saved = right["serial_s"] - left["serial_s"]
    more_reads = methods[a]["reads"] - methods[b]["reads"]
    fetch = time_saved / more_reads if more_reads else None
    return dict(**compare_choices(first[a], first[b], labels),
                human_saved_s=right["human_s"]-left["human_s"], serial_saved_s=time_saved,
                human_break_even_s=break_even(left, right),
                serial_break_even_s=break_even(left, right, serial=True),
                fetch_break_even_s=fetch if fetch is not None and fetch >= 0 else None,
                serial_costs=sensitivity(left, right, [0, 30, 60, 180, 600], serial=True))


def summarize(data, manifest):
    labels, runs = audit(data, manifest)
    methods, detail = {}, {}
    for m, batches in runs.items():
        methods[m], detail[m] = method_stats(m, batches, labels, data, BUDGET)
    first = {m: batches[0] for m, batches in runs.items()}
    pairs = ["AL", "AT", "PL", "AF", "AP", "FL", "RA", "RL", "LT", "PT", "FT", "RT", "PX", "LX"]
    contrasts = {a+"-"+b: contrast(a, b, first, labels, methods, detail) for a, b in pairs}
    opened = {i for i, r in first["A"].items() if r.line}
    chosen = {i for i in labels if first["P"][i].line != first["L"][i].line}
    readings = {m: reading(opened, first["T"], first[m], labels) for m in "LP"}
    for m, full in (("A", "P"), ("F", "L")):
        readings[full]["live_replay_differences"] = sorted(
            i for i in labels if first[m][i].choice != first[full if i in opened else "T"][i].choice)
    return dict(inputs=dict(n=N, methods={m: methods[m] for m in "TLPAFR"}),
                control=methods["X"], detail=detail, contrasts=contrasts, evidence=readings,
                different_passages=len(chosen), different_opened=len(chosen & opened),
                same_input=same_input(runs), overlap_excluded=sorted(OVERLAP),
                reread=replay(data, labels, runs), assumptions=PLAN["assumptions"], review_budget=BUDGET)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, nargs="?", default=RESULTS)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--calculator", type=Path)
    args = parser.parse_args()
    data = json.loads(args.results.read_bytes())
    manifest = json.loads(MANIFEST.read_bytes())
    report = summarize(data, manifest)
    if args.csv:
        with args.csv.open("x", encoding="utf8", newline="") as f:
            f.write(paired_csv(data, manifest))
    if args.calculator:
        from trials.evidence_calculator import write_calculator
        write_calculator(args.calculator, report["inputs"])
    print(json.dumps(report, allow_nan=False, indent=2))
