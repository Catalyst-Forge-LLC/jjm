"""Verify stored approval and review decisions and recompute paired scenario costs offline."""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path
from statistics import fmean

from trials import feedback_scores as prior, recall_stream as stream
from trials.feedback_run import read
from trials.recall_memory import POLICIES
from trials.wiki_data import fingerprint

SEEDS = stream.old.SEEDS
ARMS = ("wait", "selective", "case")
EXTRA = ("case", "gap", "random")


def validate(row):
    if set(row) != set(stream.KEYS) or any(type(x) is not int or x < 0 for x in row.values()):
        raise ValueError("Invalid counts")
    prior.validate_counts({k: row[k] for k in prior.FIELDS})
    if (row["reviews"] > row["n"] or row["extra_wrong"] > row["extra"]
            or row["cards"] > row["reviews"] or row["extra"] > row["reviews"] or row["outside"] > row["n"]-row["reviews"]
            or row["ask_queued"] > row["ask_items"] or row["ask_items"] > row["asks"]
            or row["declines"] > row["asks"] or row["asks"] > row["proposals"]
            or row["lag"] < row["asks"]):
        raise ValueError("Inconsistent requests or extra checks")


def audit(record, window, material, *, full=False):
    sources, tags, blocks = material
    paths = record["paths"]
    if (record["fields"] != list(stream.KEYS) or record["seeds"] != SEEDS
            or set(paths) != set(POLICIES) or record["sources"] != sources or record["window"] != window
            or record["calls"] != sum(b[3] for b in blocks)):
        raise ValueError("Wrong stream, provenance, policy, or calls")
    base_checks = sum(s.queued for b in blocks for s in b[0])
    for mode, p in paths.items():
        if len(p["seeds"]) != SEEDS or len(p["proof"]) != SEEDS:
            raise ValueError("Incomplete reviewer histories")
        for b, row in zip(blocks, p["sums"], strict=True):
            validate(row)
            if row["n"] != len(b[0])*SEEDS or row["reviews"]-row["extra"] != SEEDS*sum(s.queued for s in b[0]):
                raise ValueError("Block coverage changed")
        for j, key in enumerate(stream.KEYS):
            if sum(row[key] for row in p["sums"]) != sum(seed[j] for seed in p["seeds"]):
                raise ValueError("Block and seed totals differ")
        for i, values in enumerate(p["seeds"]):
            row = dict(zip(stream.KEYS, values, strict=True))
            validate(row)
            base = dict(zip(stream.KEYS, paths["base"]["seeds"][i], strict=True))
            now = dict(zip(stream.KEYS, paths["immediate"]["seeds"][i], strict=True))
            if (row["n"] != len(tags) or row["reviews"]-row["extra"] != base_checks
                    or row["correct"]-row["fixes"]+row["losses"] != base["correct"]
                    or (row["cards"] < row["extra"] if mode == "case" else row["cards"] != 0)
                    or row["extra"] and mode not in EXTRA or row["declines"] and mode != "selective"
                    or mode == "wait" and (row["proposals"] > now["proposals"] or
                        any(row[k] != now[k] for k in ("drafts", "after", "correct", "edits", "retired", "outside")))):
                raise ValueError("Unpaired approvals or inspections")
    bridge = read(stream.old.RUNS["route"]) if window == "repeat" else None
    # Rebuild the receipt for every decision and prompt. Rerun times are not evidence about original clocks.
    for seed in range(SEEDS if full else 1):
        paired = stream.paired(blocks, tags, seed, bridge)
        for mode, result in paired.items():
            snap, p = stream.snapshot(result), paths[mode]
            if (p["proof"][seed] != fingerprint(snap) or seed == 0 and p["example"] != snap
                    or [sum(r[k] for r in result[0]) for k in stream.KEYS[:-1]] != p["seeds"][seed][:-1]):
                raise ValueError("Decision replay differs from saved records")


def contrasts(histories, ref):
    summary = prior.compare(histories, ref)
    summary["wait_sensitivity"] = {
        str(seconds): prior.interval([b["serial_s"]-a["serial_s"]+(b["asks"]-a["asks"])*seconds
                                     for a, b in zip(histories, ref, strict=True)])
        for seconds in (0, 30, 120)}
    return summary


def reading_costs(case, other):
    """Exploratory cost of reading the precedent beyond an ordinary inspection."""
    checks = fmean(r["cards"] for r in case)
    savings = [b["serial_s"]-a["serial_s"] for a, b in zip(case, other, strict=True)]
    return dict(break_even_s=fmean(savings)/checks if checks else None,
                serial_s_saved={str(price): fmean(delta-price*row["cards"]
                                                  for delta, row in zip(savings, case, strict=True))
                                for price in (0, 15, 30, 60)})


def summarize(record):
    histories, means, paths, cases = {}, {}, {}, {}
    seeds = record["seeds"]
    for mode, name in POLICIES.items():
        p = record["paths"][mode]
        series = [prior.cost(dict(zip(stream.KEYS, row, strict=True))) for row in p["seeds"]]
        mean = prior.average(series)
        blocks = prior.block_means(p["sums"], seeds)
        mean["avg_open_active"] = mean.pop("active") / len(blocks)
        mean["final_pending"] = blocks[-1]["pending_end"]
        del mean["pending_end"]
        mean["blocks_per_ask"] = mean["lag"]/mean["asks"] if mean["asks"] else None
        histories[mode], means[mode] = series, mean
        paths[mode] = dict(name=name, blocks=blocks)
        if mode in ARMS:
            e = p["example"]
            cases[mode] = stream.annotate(e["requests"], e["journal"], e["events"])
    against_base = {mode: contrasts(v, histories["base"]) for mode, v in histories.items() if mode != "base"}
    vs_now = contrasts(histories["wait"], histories["immediate"])
    controls = {k: contrasts(histories["case"], histories[k]) for k in ("random", "gap")}

    def better(delta):
        return all(delta[k]["mean"] > 0 for k in ("post", "human_s", "serial_s", "outside"))

    passes = {mode: better(against_base[mode]) for mode in ARMS}
    passes["case"] &= all(c["post"]["mean"] > 0 and c["serial_s"]["mean"] > 0 for c in controls.values())
    wait = means["wait"]
    saved = vs_now["serial_s"]["mean"]
    reading = {k: reading_costs(histories["case"], histories[k]) for k in ("base", "gap", "random")}
    report = dict(means=means, calls=record["calls"], vs_base=against_base, wait_vs_immediate=vs_now,
                  case_reading=reading,
                  case_vs_controls=controls, passes=passes, delay_break_even_s=saved/wait["asks"] if wait["asks"] else None,
                  timing_test=vs_now["human_s"]["mean"] > 0 and saved > 0)
    return report, paths, cases


def produce(records):
    report, viewer, cases = dict(seeds=SEEDS, windows={}), dict(seeds=SEEDS, models={}), {}
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    fields = [*stream.KEYS[:-1], "human_s", "machine_s", "serial_s"]
    writer.writerow(["window", "strategy", "block", *fields])
    for w, label in stream.WINDOWS.items():
        scores, paths, cases[w] = summarize(records[w])
        report["windows"][w] = scores
        n = int(scores["means"]["base"]["n"])
        viewer["models"][w] = dict(name=label, n=n, paths=paths)
        for mode, path in paths.items():
            for i, r in enumerate(path["blocks"], 1):
                writer.writerow([w, mode, i, *(round(r[k], 9) for k in fields)])
    return report, viewer, table.getvalue(), cases


def load_records(*, full=False):
    records = {}
    for window, path in stream.RUNS.items():
        record = read(path)
        audit(record, window, stream.inputs(window), full=full)
        records[window] = record
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("report", "viewer", "cases", "archive", "csv"):
        parser.add_argument("--"+key, type=Path)
    parser.add_argument("--verify", action="store_true", help="Recompute all paired decision histories")
    args = parser.parse_args()
    if bool(args.cases) != bool(args.archive):
        parser.error("Use --archive and --cases together for the local-only history")
    report, viewer, table, examples = produce(load_records(full=args.verify))
    for w, scores in report["windows"].items():
        print(w, "raw %, after checks %, total min, requests, extra checks")
        for k, m in scores["means"].items():
            print(k, *(round(z, 3) for z in (100*m["accuracy"], 100*m["post"], m["serial_s"]/60,
                                             m["proposals"], m["extra"])))
    if args.report:
        prior.write(args.report, json.dumps(report, allow_nan=False, separators=(",", ":"))+"\n")
    if args.csv:
        prior.write(args.csv, table)
    if args.viewer:
        from trials.recall_viewer import write_viewer

        write_viewer(args.viewer, viewer)
    if args.cases:
        from trials import feedback_data, recall_data
        from trials.recall_cases import write_cases

        sources = dict(june=recall_data.split(args.archive)[2], repeat=feedback_data.split(args.archive)[2])
        write_cases(args.cases, sources, examples)


if __name__ == "__main__":
    main()
