"""Exploratory checks specified after the primary results. Never choose the default with these."""
from __future__ import annotations

import argparse
import json
from math import fsum
from pathlib import Path
from random import Random
from time import perf_counter_ns

from trials.verify_fit import GRID, LOCAL, MODELS, load_trials, read, replay
from trials.verify_grid import BUDGET
from trials.verify_policy import choose
from trials.verify_scores import scenario
from trials.verify_uncertainty import DRAWS, SEED, paired
from trials.verify_work import PRIORITY_EXTRA, _saved, priority_ids


def alerts(titles, local, models):
    """Which stories would C have reread? Send these to people and retain the title decisions."""
    _, _, scores = choose("C", titles, local, models)
    return sorted(titles, key=lambda i: (-max(scores.get(i, {}).values(), default=-1.), i))


def priority_draws(wrong, risks, n_priority, seconds, draws=DRAWS):
    """Reassign invented consequences, keeping the same G answers and risk estimates."""
    ids = sorted(risks)
    rng = Random(SEED)
    base = sorted(ids, key=lambda i: (-risks[i], i))
    values = {i: [_saved(risks[i], False), _saved(risks[i], True)] for i in ids}
    advantages = []
    for _ in range(draws):
        front = set(rng.sample(ids, n_priority))
        value = sorted(ids, key=lambda i: (-values[i][i in front], i))
        a, b = [scenario(wrong, order, front, seconds, extra=PRIORITY_EXTRA) for order in (base, value)]
        advantages.append(a["serial_s"]-b["serial_s"])
    advantages.sort()
    return dict(draws=draws, mean_saved_s=fsum(advantages)/draws, median_saved_s=advantages[draws//2],
                central_95=[advantages[int(draws*.025)], advantages[int(draws*.975)]],
                faster=sum(v > 1e-6 for v in advantages), slower=sum(v < -1e-6 for v in advantages))


def explore(trials, saved):
    manifest, _, _, grid, local, _ = trials
    paths = replay(trials, saved)
    t, c, g = (paths[key] for key in "TCG")
    start = perf_counter_ns()
    titles = {i: rows[0][2] for i, rows in grid["test"].items()}
    order = alerts(titles, local["test"], saved["models"])
    elapsed = perf_counter_ns()-start
    if set(order[:BUDGET]) != {i for i, line in c["selected"].items() if line}:
        raise ValueError("The alerts must select the original C stories")
    ns = t["time_ns"]["jev"] + c["time_ns"]["local"] + c["time_ns"]["acquisition"] + elapsed
    labels = {r[0]: r[1] for r in manifest["test"]}
    priority = priority_ids(labels)
    wrong = {i for i in labels if t["choices"][i] != labels[i]}
    result = scenario(wrong, order, priority, ns/1e9)
    baseline = scenario(wrong, t["ranking"]["mixed"], priority, sum(t["time_ns"].values())/1e9)
    interval = paired(labels, t["choices"], order, t["choices"], t["ranking"]["mixed"], priority, BUDGET)
    errors = {i for i in labels if g["choices"][i] != labels[i]}
    return dict(alerts=result, policy_ns=elapsed, serial_saved_s=baseline["serial_s"]-result["serial_s"],
                paired=interval, priority_sensitivity=priority_draws(
                    errors, g["risks"], len(priority), sum(g["time_ns"].values())/1e9))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--grid", type=Path, default=GRID)
    cli.add_argument("--local", type=Path, default=LOCAL)
    cli.add_argument("--models", type=Path, default=MODELS)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    result = explore(load_trials(args.grid, args.local), read(args.models))
    text = json.dumps(result, indent=2, allow_nan=False)
    if args.out:
        with args.out.open("x", encoding="utf8", newline="\n") as out:
            out.write(text + "\n")
    print(text)
