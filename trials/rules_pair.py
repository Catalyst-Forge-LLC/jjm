"""Separate exploratory test of one explicit editorial instruction on a recurrent section pair."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from time import perf_counter_ns
import json

from trials import rules_draft as d, rules_jev, verify_grid as grid
from trials.rules_data import HERE, fingerprint, split
from trials.verify_audit import check_row
from trials.verify_policy import KEYS, choice, ranked

INSTRUCTION = "For Politics and conflicts versus Crime and law, file by the main event. Prefer Crime and law for a specific offense or legal proceeding, even involving a politician. Prefer Politics and conflicts for government policy, protests or organized hostilities, even if police or prisons are involved. Other sections remain available."
PAIR = ("crime", "politics")
LOG = HERE / "rules-pair.json"


def recurrent(manifest, rows):
    periods = {}
    for name in d.EARLY:
        counts = Counter()
        for uid, label, *_ in manifest[name]:
            pred = choice(rows[name][uid][2])
            if pred != label:
                counts[tuple(sorted((label, pred)))] += 1
        if not counts or min(counts, key=lambda k: (-counts[k], k)) != PAIR:
            raise ValueError("No recurring leading pair for this proposed question")
        periods[name] = dict(n=sum(counts.values()), pair=counts[PAIR])
    return periods


def schedule(rows):
    return [i for i, row in rows.items()
            if tuple(sorted(KEYS[j] for j in ranked(row[2])[:2])) == PAIR]


def order(i):
    keys = ("repeat", "instruction")
    return keys if int(fingerprint(["editorial", i])[:2], 16) % 2 else keys[::-1]


def questions():
    base = grid.template()
    criterion = base["criteria"][0]
    updated = dict(criterion, question=criterion["question"] + " " + INSTRUCTION, version="2")
    return dict(repeat=base, instruction=dict(base, criteria=[updated]))


def identity(log):
    return dict(source=fingerprint(log), instruction=INSTRUCTION, model=grid.DIGEST,
                version=log["version"], rendering=grid.RENDERING_DIGEST)


def audit(data, log, manifest, rows):
    if ("failure" in data or data["identity"] != identity(log)
            or data["history"] != recurrent(manifest, rows)
            or any(type(data[k]) is not int or data[k] <= 0 for k in ("find_ns", "route_ns", "warm_ns"))):
        raise ValueError("Invalid paired run or changed source")
    plan = [(i, k) for i in schedule(rows["test"]) for k in order(i)]
    results = {k: {} for k in questions()}
    for (i, key), (method, row) in zip(plan, data["calls"], strict=True):
        if key != method:
            raise ValueError("Wrong reread order")
        results[key][i] = check_row(row, i, 0)
    return results


def run(archive, log, endpoint, out):
    manifest, train, groups, _ = split(archive)
    rows = rules_jev.audit(log, manifest)
    start = perf_counter_ns()
    history = recurrent(manifest, rows)
    find_ns = perf_counter_ns()-start
    q = questions()
    titles = {r[0]: r[:3] for r in groups["test"]}
    start = perf_counter_ns()
    ids = schedule(rows["test"])
    route_ns = perf_counter_ns()-start
    result = dict(identity=identity(log), find_ns=find_ns, route_ns=route_ns,
                  history=history, calls=[])

    def save():
        out.seek(0)
        json.dump(result, out, separators=(",", ":"), allow_nan=False)
        out.write("\n")
        out.truncate()
        out.flush()

    try:
        with grid.connection(endpoint) as (profiles, server):
            grid.check(server, log["version"])
            result["warm_ns"] = grid.call(profiles, "jev", q["repeat"], train[0][:3])[3]
            print("Pairs", len(ids), flush=True)
            for j, i in enumerate(ids):
                for key in order(i):
                    result["calls"].append([key, grid.call(profiles, "jev", q[key], titles[i])])
                if (j+1) % 50 == 0:
                    grid.check(server, log["version"])
                    print(j+1, "pairs complete", flush=True)
                    save()
            grid.check(server, log["version"])
        audit(result, log, manifest, rows)
        save()
    except Exception as exc:
        result["failure"] = type(exc).__name__
        save()
        raise


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--log", type=Path, default=d.LOGS["jev"])
    cli.add_argument("--ollama", required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    with args.out.open("x", encoding="utf8", newline="\n") as stream:
        run(args.archive, d.read(args.log), args.ollama, stream)
