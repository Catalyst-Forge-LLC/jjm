"""Retrospective reuse diagnostic. Nothing here may select a rule or change decisions."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from trials import feedback_stream as stream
from trials.feedback_scores import FIELDS, audit, read, write


def classify(events, journal):
    """Count shared hits for each involved rule, and each changed decision only once."""
    histories = {tuple(e["rule"]): [] for e in events if e["action"] == "promote"}
    totals = Counter(proposals=len(histories))
    for _, _, original, answer, checked, _, tag, applied, _ in journal:
        if not applied:
            continue
        totals["changes"] += 1
        totals["shared"] += len(applied) > 1
        if answer == tag:
            totals["fix_in" if checked else "fix_out"] += 1
        elif original == tag:
            totals["loss_in" if checked else "loss_out"] += 1
        effect = int(answer == tag) - int(original == tag)
        for rule in applied:
            histories[tuple(rule)].append(effect)
    for effects in histories.values():
        if not effects:
            totals["unused"] += 1
        else:
            net = sum(effects)
            totals["helpful" if net > 0 else "harmful" if net < 0 else "even"] += 1
    return totals


def measure(model, record):
    material = stream.inputs(model)
    audit(record, material)
    sources, tags, predictions, cues, vocab_ns = material
    blocks = stream.prepare(list(tags), predictions, sources["model"], cues, vocab_ns)
    result = {}
    for mode in ("guarded", "checked"):
        totals = Counter()
        for seed, stored in enumerate(record["paths"][mode]["seeds"]):
            rows, events, journal = stream.simulate(blocks, tags, seed, mode, trace=True)
            if [sum(row[k] for row in rows) for k in FIELDS[:-1]] != stored[:-1]:
                raise ValueError("Decision totals changed during diagnosis")
            totals.update(classify(events, journal))
        result[mode] = {k: totals[k] / stream.SEEDS for k in (
            "proposals", "unused", "helpful", "even", "harmful", "changes", "shared",
            "fix_in", "fix_out", "loss_in", "loss_out")}
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    data = {}
    for model, path in stream.RUNS.items():
        data[model] = measure(model, read(path))
        print(model, data[model], flush=True)
    if args.out:
        write(args.out, json.dumps(data, indent=2) + "\n")
