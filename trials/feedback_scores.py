"""Score the stored correction streams, separating measured processing from simulated work."""
from __future__ import annotations

import argparse
import csv
import io
import json
from math import ceil
from pathlib import Path
from statistics import fmean

from trials import feedback_stream as stream
from trials.feedback_human import effort
from trials.feedback_learn import FREEZE, POLICIES
from trials.feedback_run import read
from trials.feedback_viewer import write_viewer

FIELDS = [*stream.COUNT_KEYS, "ns"]


def validate_counts(row):
    n = row["n"]
    if (row.keys() != set(FIELDS) or any(type(x) is not int or x < 0 for x in row.values())
            or row["ns"] == 0 or row["correct"] > n or row["after"]+row["residual"] != n
            or row["edits"] != row["review_fixes"]+row["review_spoils"] or row["edits"] > row["reviews"]
            or row["after"] != row["correct"] + row["review_fixes"] - row["review_spoils"]
            or row["outside"] > n-row["correct"] or row["new_outside"] > row["losses"]
            or row["fixes"]+row["losses"] > row["changed"]):
        raise ValueError("Inconsistent history or timing")


def audit(record, material, *, full=False):
    sources, tags, predictions, cues, vocab_ns = material
    if (record["sources"] != sources or record["seeds"] != stream.SEEDS or record["fields"] != FIELDS
            or record["paths"].keys() != POLICIES.keys()):
        raise ValueError("Feedback provenance or methods changed")
    blocks = stream.prepare(list(tags), predictions, sources["model"], cues, vocab_ns)
    for (stories, _, _, calls), (base, extra, count) in zip(blocks, record["timing"], strict=True):
        if count != calls or not all(type(x) is int and x > 0 for x in (base, extra)):
            raise ValueError("Wrong timing or call count")
    for mode, path in record["paths"].items():
        if len(path["seeds"]) != stream.SEEDS:
            raise ValueError("Missing seed")
        for (stories, *_), row in zip(blocks, path["sums"], strict=True):
            validate_counts(row)
            if (row["n"] != len(stories)*stream.SEEDS or row["proposals"] > stream.SEEDS
                    or row["reviews"] != sum(s.queued for s in stories)*stream.SEEDS):
                raise ValueError("Differing coverage or inspection count")
        for seed, values in enumerate(path["seeds"]):
            totals = dict(zip(FIELDS, values, strict=True))
            validate_counts(totals)
            if (totals["n"] != len(tags) or totals["reviews"] != 114
                    or totals["correct"]-totals["fixes"]+totals["losses"]
                    != record["paths"]["base"]["seeds"][seed][FIELDS.index("correct")]):
                raise ValueError("Wrong sample or unpaired results")
        for j, name in enumerate(FIELDS):
            if sum(row[j] for row in path["seeds"]) != sum(row[name] for row in path["sums"]):
                raise ValueError("Block and seed totals differ")
        if sum(row[1] for row in path["frequency"]) != sum(row["proposals"] for row in path["sums"]):
            raise ValueError("Rule ledger is incomplete")
        # Exact decisions are deterministic. Timers are those of the first measurement.
        _, events, journal = stream.simulate(blocks, tags, 0, mode, trace=True)
        if events != path["example"]["events"] or journal != path["example"]["journal"]:
            raise ValueError("Example history has drifted")
    if full:
        replay = stream.summarize(blocks, tags)
        for mode, original in record["paths"].items():
            repeated = replay[mode]
            for a, b in zip(original["seeds"], repeated["seeds"], strict=True):
                b[-1] = a[-1]
            for name in ("sums", "example"):
                a, b = original[name], repeated[name]
                for x, y in zip(a if name == "sums" else a["blocks"],
                                b if name == "sums" else b["blocks"], strict=True):
                    y["ns"] = x["ns"]
            if original != repeated:
                raise ValueError("Decision replay mismatch")


def cost(row):
    work = effort(row["reviews"], row["edits"], row["residual"], row["proposals"])
    work["retirement_s"] = 30*row["retired"]
    work["human_s"] += work["retirement_s"]
    work["machine_s"] = row["ns"]/1e9
    work["serial_s"] = work["human_s"] + work["machine_s"]
    return dict(row, **work, accuracy=row["correct"]/row["n"], post=row["after"]/row["n"])


def average(rows):
    return {k: fmean(r[k] for r in rows) for k in rows[0]}


def interval(values):
    values = sorted(values)
    return dict(mean=fmean(values), low=values[ceil(.025*len(values))-1],
                high=values[ceil(.975*len(values))-1], positive=sum(x > 0 for x in values))


def compare(a, b):
    """All deltas are paired. Positive favors the first policy."""
    pairs = list(zip(a, b, strict=True))
    result = {key: interval([scale*(x[key]-y[key]) for x, y in pairs]) for key, scale in (
        ("accuracy", 100), ("post", 100), ("outside", -1), ("human_s", -1), ("serial_s", -1))}
    result["repair_sensitivity"] = {str(delay): fmean(
        y["serial_s"]-x["serial_s"]+(y["residual"]-x["residual"])*(delay-180)
        for x, y in pairs) for delay in (0, 60, 180, 600)}
    return result


def block_means(sums, seeds):
    blocks = []
    for row in sums:
        mean = {k: v/seeds for k, v in row.items() if k != "ns"}
        mean.update(n=row["n"]//seeds, machine_s=row["ns"]/seeds/1e9)
        # Fixed queues have integral review counts. Variable inspection budgets can have fractional means.
        if mean["reviews"].is_integer():
            mean["reviews"] = int(mean["reviews"])
        mean["human_s"] = (mean["reviews"]*15 + mean["edits"]*30 + mean["residual"]*180
                           + mean["proposals"]*60 + mean["retired"]*30)
        mean["serial_s"] = mean["human_s"] + mean["machine_s"]
        blocks.append(mean)
    return blocks


def period(rows):
    totals = {k: sum(r[k] for r in rows) for k in
              ("n", "correct", "after", "outside", "new_outside", "proposals", "retired", "serial_s", "human_s")}
    return dict(totals, accuracy=totals["correct"]/totals["n"], post=totals["after"]/totals["n"])


def summarize(record):
    histories, scores, paths = {}, {}, {}
    for name in POLICIES:
        path = record["paths"][name]
        histories[name] = [cost(dict(zip(FIELDS, row, strict=True))) for row in path["seeds"]]
        blocks = block_means(path["sums"], record["seeds"])
        paths[name] = dict(name=POLICIES[name], blocks=blocks)
        scores[name] = dict(mean=average(histories[name]), early=period(blocks[:FREEZE]),
                            late=period(blocks[FREEZE:]), vs_base=compare(histories[name], histories["base"]))
    guarded = scores["guarded"]["mean"]
    base = scores["base"]["mean"]
    pilot = (guarded["serial_s"] < base["serial_s"] and guarded["human_s"] < base["human_s"]
             and guarded["post"] > base["post"] and guarded["outside"] < base["outside"])
    late, fixed = scores["guarded"]["late"], scores["frozen"]["late"]
    continuous = late["serial_s"] < fixed["serial_s"] and late["post"] > fixed["post"]
    contrasts = {k: compare(histories["guarded"], histories[k]) for k in POLICIES if k != "guarded"}
    return dict(paths=scores, guarded_vs=contrasts, pilot=pilot, beats_freeze=continuous,
                jev_calls=sum(r[2] for r in record["timing"])), paths


def produce(records):
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["model", "strategy", "block", "n", "raw_correct", "after_checks", "checks",
                     "edits", "residual", "proposals", "retirements", "active_start", "fixed", "lost",
                     "new_outside", "machine_s", "human_s", "serial_s"])
    result = dict(n=1143, seeds=stream.SEEDS, models={})
    viewer = dict(n=result["n"], seeds=result["seeds"], models={})
    examples = {}
    for model, name in stream.MODELS.items():
        scores, paths = summarize(records[model])
        result["models"][model] = scores
        viewer["models"][model] = dict(name=name, paths=paths)
        examples[model] = {k: v["example"] for k, v in records[model]["paths"].items()}
        for k, path in paths.items():
            for idx, r in enumerate(path["blocks"], 1):
                writer.writerow([model, k, idx, *(round(r[key], 8) for key in (
                    "n", "correct", "after", "reviews", "edits", "residual", "proposals", "retired",
                    "active", "fixes", "losses", "new_outside", "machine_s", "human_s", "serial_s"))])
    return result, viewer, table.getvalue(), examples


def write(path, content):
    with path.open("x", encoding="utf8", newline="\n") as out:
        out.write(content)


def load_records(*, full=False):
    records = {}
    for model, path in stream.RUNS.items():
        records[model] = read(path)
        audit(records[model], stream.inputs(model), full=full)
    return records


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("report", "csv", "viewer", "cases", "archive"):
        cli.add_argument("--"+key, type=Path)
    cli.add_argument("--verify", action="store_true", help="Replay all 200 histories per policy")
    args = cli.parse_args()
    if bool(args.cases) != bool(args.archive):
        cli.error("Use --archive and --cases together for the local rule history")
    result, viewer, table, examples = produce(load_records(full=args.verify))
    for model, info in result["models"].items():
        for mode, stats in info["paths"].items():
            row = stats["mean"]
            print(model, mode, round(100*row["accuracy"], 2), round(100*row["post"], 2),
                  round(row["serial_s"]/60, 2), "min", round(row["proposals"], 2), "drafts")
    if args.report:
        write(args.report, json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n")
    if args.csv:
        write(args.csv, table)
    if args.viewer:
        write_viewer(args.viewer, viewer)
    if args.cases:
        from trials.feedback_cases import write_cases
        from trials.feedback_data import split

        _, _, stories = split(args.archive)
        write_cases(args.cases, stories, examples)


if __name__ == "__main__":
    main()
