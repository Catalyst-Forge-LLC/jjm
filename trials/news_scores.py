"""Audit the nine timed passes and recompute their headline results without inference."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from statistics import median

from trials.news_timing import BELOW, DIGEST, OPTIONS, ORDER, QUESTION, SIZE, SOURCE

RESULTS = Path(__file__).with_name("news-results.json")


def analyze(data):
    if (data["archive"], data["model"], data["threshold"], data["question"]) != (SOURCE, DIGEST, BELOW, QUESTION):
        raise ValueError("Dataset, model or routing policy changed")
    rows = data["rows"]
    if len(rows) != SIZE or len({r[0] for r in rows}) != SIZE or any(label not in OPTIONS for _, label in rows):
        raise ValueError("Unexpected test sample")
    runs = data["runs"]
    if "".join(r["method"] for r in runs) != "".join(ORDER):
        raise ValueError("Passes incomplete or out of order")
    if not (0 < data["fitted"] <= data["earlier"] and data["fit_ns"] > 0):
        raise ValueError("Invalid fit")
    result = {}
    for method in ORDER[0]:
        passes = [r for r in runs if r["method"] == method]
        if len(passes) != len(ORDER):
            raise ValueError("Expected three repeats")
        ns, correct, calls = [], [], []
        for run in passes:
            values = run["decisions"]
            if len(values) != SIZE or type(run["ns"]) is not int or run["ns"] <= 0:
                raise ValueError("Incomplete or untimed pass")
            for choice, count in values:
                expected = {"S": (0,), "D": (1,), "R": (0, 1)}[method]
                if choice not in OPTIONS or type(count) is not int or count not in expected:
                    raise ValueError("Invalid selection or call count")
            ns.append(run["ns"])
            correct.append(sum(choice == target for (choice, _), (_, target) in zip(values, rows, strict=True)))
            calls.append(sum(n for _, n in values))
        result[method] = dict(seconds=[n / 1e9 for n in ns], median_s=median(ns) / 1e9,
                              correct=correct, calls=calls,
                              varied=sum(len({tuple(r["decisions"][i]) for r in passes}) > 1 for i in range(SIZE)))

    changes = []
    for i in range(0, len(runs), 3):
        batch = {r["method"]: r["decisions"] for r in runs[i:i+3]}
        wins = losses = fixes = regressions = 0
        for j, (_, target) in enumerate(rows):
            small = batch["S"][j][0]
            direct = batch["D"][j][0]
            routed, used = batch["R"][j]
            if not used and small != routed:
                raise ValueError("Inconsistent unforwarded decision")
            wins += direct != target == routed
            losses += direct == target != routed
            fixes += small != target == routed
            regressions += small == target != routed
        changes.append(dict(wins_vs_direct=wins, losses_vs_direct=losses,
                            fixes_vs_small=fixes, regressions_vs_small=regressions))

    saved = result["D"]["median_s"] - result["R"]["median_s"]
    return dict(methods=result, changes=changes, saved_s=saved, saved_percent=saved/result["D"]["median_s"]*100,
                fit_s=data["fit_ns"]/1e9, saved_after_fit_s=saved-data["fit_ns"]/1e9)


def comparison_csv(data):
    """One line per story, with the stable decisions from all three repeats."""
    report = analyze(data)
    if any(s["varied"] for s in report["methods"].values()):
        raise ValueError("Cannot collapse changing decisions into a single result")
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["uci_id", "reference", "small_model", "larger_model", "jjm", "asked_larger_model"])
    small, direct, routed = (run["decisions"] for run in data["runs"][:3])
    for (rid, target), (s, _), (d, _), (r, calls) in zip(data["rows"], small, direct, routed, strict=True):
        if type(rid) is not int or rid <= 0:
            raise ValueError("Invalid UCI identifier")
        writer.writerow([rid, target, s, d, r, "yes" if calls else "no"])
    return table.getvalue()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="write stable per-story decisions to a new file")
    args = parser.parse_args()
    evidence = json.loads(RESULTS.read_bytes())
    print(json.dumps(analyze(evidence), indent=2))
    if args.csv:
        contents = comparison_csv(evidence)
        with args.csv.open("x", encoding="utf8", newline="") as stream:
            stream.write(contents)
