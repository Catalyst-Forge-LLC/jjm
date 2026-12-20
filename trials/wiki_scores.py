"""Offline audit of the frozen Wikinews passes. Replays and resamples use saved choices only."""
from __future__ import annotations

import argparse
import csv
import io
import json
import math
import random
from pathlib import Path
from statistics import mean, median
from typing import NamedTuple

from trials.news_timing import OPTIONS
from trials.wiki_data import MANIFEST, PLAN, SIZE, fingerprint, ordering

RESULTS = Path(__file__).with_name("wiki-results.json")
SEED = 20261220
DRAWS = 5000


class Decision(NamedTuple):
    choice: str
    calls: int
    score: float | None
    elapsed_ns: int


def positive_int(value):
    return type(value) is int and value > 0


def audit(data, manifest):
    if manifest["plan"] != PLAN or data["manifest"] != fingerprint(manifest):
        raise ValueError("Manifest or frozen plan changed")
    if (not positive_int(data["fit_ns"]) or not positive_int(data["fitted"])
            or "train_counts" in manifest and data["fitted"] > sum(manifest["train_counts"].values())):
        raise ValueError("Invalid fit")
    if "warm_ns" in data and not positive_int(data["warm_ns"]):
        raise ValueError("Invalid warm-up")
    test = manifest["test"]
    labels = {uid: label for uid, label, _, _ in test}
    if (len(test) != SIZE or len(labels) != SIZE or manifest["majority"] not in OPTIONS
            or any(not positive_int(uid) or label not in OPTIONS for uid, label in labels.items())):
        raise ValueError("Unexpected test sample or labels")

    runs = data["runs"]
    schedule = PLAN["methods"]
    if any("failure" in run for run in runs):
        raise ValueError("Failed pass in checkpoint")
    if len(runs) != sum(map(len, schedule)):
        raise ValueError("Incomplete or extra passes")
    rounds = []
    pending = iter(runs)
    for number, methods in enumerate(schedule):
        expected = [test[i][0] for i in ordering(number)]
        batch = {}
        for method in methods:
            run = next(pending)
            if type(run["round"]) is not int or (run["round"], run["method"]) != (number, method):
                raise ValueError("Passes out of order")
            if len(run["rows"]) != SIZE or not positive_int(run.get("ns")):
                raise ValueError("Incomplete or untimed pass")
            rows = {}
            for uid, row in zip(expected, run["rows"], strict=True):
                rid, choice, calls, score, elapsed = row
                if type(rid) is not int or rid != uid:
                    raise ValueError("Story ID or order changed")
                if choice not in OPTIONS or not positive_int(elapsed):
                    raise ValueError("Invalid choice or elapsed time")
                if method in ("S", "R"):
                    if type(score) not in (float, int) or not 0 <= score <= 1:
                        raise ValueError("Missing or invalid primary score")
                elif score is not None:
                    raise ValueError("Unexpected primary score")
                required = int(score < PLAN["threshold"]) if method == "R" else int(method != "S")
                if type(calls) is not int or calls != required:
                    raise ValueError("Call count contradicts the method or strict cutoff")
                rows[uid] = Decision(choice, calls, score, elapsed)
            if sum(r.elapsed_ns for r in rows.values()) > run["ns"]:
                raise ValueError("Row times exceed sequential pass time")
            batch[method] = rows
        rounds.append(batch)
    return labels, rounds


def nearest_rank(ordered, q):
    return ordered[math.ceil(q * len(ordered)) - 1]


def middle95(values):
    ordered = sorted(values)
    return [nearest_rank(ordered, q) for q in (0.025, 0.975)]


def resample(hits, calls):
    # Keep the manifest's order for both simulations, regardless of the timed order.
    s, h, r = (list(hits[m].values()) for m in "SHR")
    n = len(s)
    rng = random.Random(SEED)
    gains = [b - a for a, b in zip(s, h, strict=True)]
    baseline = sum(s)
    random_correct = [baseline + sum(gains[i] for i in rng.sample(range(n), calls)) for _ in range(DRAWS)]

    rng = random.Random(SEED)
    paired = [a - b for a, b in zip(r, h, strict=True)]
    bootstrap = [sum(rng.choices(paired, k=n)) * 100 / n for _ in range(DRAWS)]
    return dict(random_H=dict(calls=calls, mean_correct=mean(random_correct), middle95_correct=middle95(random_correct)),
                paired_R_minus_H_95_pp=middle95(bootstrap))


def compare(labels, majority, batch):
    used = {uid for uid, row in batch["R"].items() if row.calls}
    choices = {m: {uid: r.choice for uid, r in rows.items()} for m, rows in batch.items()}
    choices["majority"] = dict.fromkeys(labels, majority)
    for m in ("H", "D"):
        if m in batch:
            choices["replay_" + m] = {uid: choices[m if uid in used else "S"][uid] for uid in labels}

    hits = {m: {uid: answers[uid] == y for uid, y in labels.items()} for m, answers in choices.items()}
    versus = {}
    for m, correct in hits.items():
        if m != "R":
            versus[m] = dict(fixes=sum(hits["R"][i] and not correct[i] for i in labels),
                             regressions=sum(correct[i] and not hits["R"][i] for i in labels),
                             changed=sum(choices[m][i] != choices["R"][i] for i in labels))

    def group(ids):
        return dict(n=len(ids), referred=len(used.intersection(ids)),
                    correct={m: sum(correct[i] for i in ids) for m, correct in hits.items()})

    groups = {label: group([i for i, y in labels.items() if y == label]) for label in OPTIONS}
    groups["non_technology"] = group([i for i, y in labels.items() if y != "technology"])
    groups["kept"] = group(labels.keys() - used)
    groups["referred"] = group(used)

    # Differences can occur between independent live passes. Keep their IDs for inspection.
    differences = {
        "R_vs_H_fixes": [i for i in labels if hits["R"][i] and not hits["H"][i]],
        "R_vs_H_regressions": [i for i in labels if hits["H"][i] and not hits["R"][i]],
        "R_vs_S_scores": [i for i in labels if batch["R"][i].score != batch["S"][i].score],
        "kept_R_vs_S": [i for i in labels if i not in used and choices["R"][i] != choices["S"][i]],
        "referred_R_vs_H": [i for i in labels if i in used and choices["R"][i] != choices["H"][i]],
    }
    for m in ("D", "J"):
        if m in batch:
            differences[m + "_vs_H"] = [i for i in labels if choices[m][i] != choices["H"][i]]
    return dict(all=group(labels), groups=groups, R_vs=versus, differing_ids=differences,
                **resample(hits, len(used)))


def analyze(data, manifest=None):
    if manifest is None:
        manifest = json.loads(MANIFEST.read_bytes())
    labels, batches = audit(data, manifest)
    rounds = [dict(round=i, **compare(labels, manifest["majority"], batch)) for i, batch in enumerate(batches)]
    methods = {}
    for method in dict.fromkeys("".join(PLAN["methods"])):
        passes = [b[method] for b in batches if method in b]
        times = [run["ns"] / 1e9 for run in data["runs"] if run["method"] == method]
        latencies = sorted(r.elapsed_ns / 1e6 for rows in passes for r in rows.values())
        correct = [sum(rows[i].choice == y for i, y in labels.items()) for rows in passes]
        varied = {field: sum(len({getattr(rows[i], field) for rows in passes}) > 1 for i in labels)
                  for field in ("choice", "calls", "score")}
        methods[method] = dict(seconds=times, median_s=median(times), pooled_median_ms=median(latencies),
                               pooled_p95_ms=nearest_rank(latencies, 0.95), correct=correct,
                               errors=[SIZE - n for n in correct], covered=[len(p) for p in passes], varied=varied,
                               calls=[sum(r.calls for r in rows.values()) for rows in passes])

    first = rounds[0]
    h, r = (methods[m] for m in "HR")
    saved = h["median_s"] - r["median_s"]
    primary = dict(round=0, n=SIZE, R_correct=r["correct"][0], H_correct=h["correct"][0],
                   **first["R_vs"]["H"], R_minus_H_pp=(r["correct"][0] - h["correct"][0]) * 100 / SIZE,
                   paired_95_pp=first["paired_R_minus_H_95_pp"], median_H_minus_R_s=saved,
                   time_saved_percent=100 * saved / h["median_s"])
    return dict(primary=primary, fit_s=data["fit_ns"] / 1e9, fitted=data["fitted"],
                warm_s=data["warm_ns"] / 1e9 if "warm_ns" in data else None,
                methods=methods, seed=SEED, draws=DRAWS, rounds=rounds)


def comparison_csv(data, manifest):
    """Preserve each pass, including any disagreements across repeated decisions."""
    labels, rounds = audit(data, manifest)
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    columns = ["archive_row", "reference", "direct_raw", "jjm_all"]
    for n in range(1, len(rounds) + 1):
        columns.extend(f"{field}_{n}" for field in ("small", "direct_rendered", "routed", "primary_score", "referred"))
    writer.writerow(columns)
    for uid, label in labels.items():
        row = [uid, label, rounds[0]["D"][uid].choice, rounds[1]["J"][uid].choice]
        for batch in rounds:
            routed = batch["R"][uid]
            row.extend([batch["S"][uid].choice, batch["H"][uid].choice, routed.choice,
                        routed.score, "yes" if routed.calls else "no"])
        writer.writerow(row)
    return table.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result_path", nargs="?", type=Path, default=RESULTS)
    parser.add_argument("--csv", type=Path, help="write the paired decisions to a new file")
    args = parser.parse_args()
    data = json.loads(args.result_path.read_bytes())
    manifest = json.loads(MANIFEST.read_bytes())
    print(json.dumps(analyze(data, manifest), indent=2, allow_nan=False))
    if args.csv:
        contents = comparison_csv(data, manifest)
        with args.csv.open("x", encoding="utf8", newline="") as stream:
            stream.write(contents)
