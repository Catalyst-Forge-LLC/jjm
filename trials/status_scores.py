"""Offline replay of model scores for the public incident phase experiment."""
from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

from jjm.adapters.base import check_weights
from trials.paired import DIGEST
from trials.status_external import EXTRA, EXTRA_MANIFEST
from trials.status_reference import identifiers
from trials.status_data import HOSTS, MANIFEST, OPTIONS

RESULTS = MANIFEST.with_name("status-results.jsonl")
STRESS = MANIFEST.with_name("status-external-results.jsonl")
PHASES = tuple(OPTIONS)


def pick(weights):
    return PHASES[weights.index(max(weights))]


def gap(weights):
    first, second, *_ = sorted(weights, reverse=True)
    return first - second


def read_rows(path=RESULTS, stress=False):
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    shape = json.loads((EXTRA_MANIFEST if stress else MANIFEST).read_bytes())["test"]
    if (len(rows) != shape["count"] or len({(r["provider"], r["update"]) for r in rows}) != len(rows)
            or len({(r["provider"], r["incident"]) for r in rows}) != shape["incidents"]):
        raise ValueError("Not the full evaluation set")
    for row in rows:
        if set(row) != {"provider", "incident", "update", "label", "raw", "jjm", "cpu", "gate"}:
            raise ValueError("Unexpected evidence fields")
        if row["label"] not in OPTIONS or row["provider"] not in (EXTRA if stress else HOSTS):
            raise ValueError("Unknown provider or label")
        for key in ("raw", "jjm", "cpu"):
            check_weights(row[key], len(PHASES))
        expected = "pass" if pick(row["jjm"]) == pick(row["cpu"]) else "hold"
        if row["gate"] != expected:
            raise ValueError("Saved check did not replay")
    metadata = json.loads(MANIFEST.with_name("status-reference.json").read_bytes())
    ref = metadata["stress" if stress else "primary"]
    if identifiers(rows) != ref["identifiers"]:
        raise ValueError("The published label sequence differs from the frozen inputs")
    for row, prediction, count in zip(rows, ref["predictions"], ref["wordCounts"], strict=True):
        row.update(keyword=prediction, phaseWords=count)
    return rows


def order(rows, key, peer=False, top=False):
    # Python's stable sort breaks ties by frozen input order. Never read a label to rank a case.
    def priority(i):
        weights = rows[i][key]
        return (peer and pick(weights) == pick(rows[i]["cpu"]), max(weights) if top else gap(weights))

    return sorted(range(len(rows)), key=priority)


def analyze(rows):
    n = len(rows)
    holds = sum(r["gate"] == "hold" for r in rows)
    fixed = n // 5

    def queue(key, budget, peer=False, top=False):
        held = set(order(rows, key, peer, top)[:budget])
        wrong = {i for i, r in enumerate(rows) if pick(r[key]) != r["label"]}
        return dict(errors=len(wrong), reviews=len(held), caught=len(wrong & held),
                    escaped=len(wrong - held), unnecessary=len(held - wrong))

    queues = {
        "direct": queue("raw", holds), "jjm": queue("jjm", holds, peer=True),
        "top": queue("raw", holds, top=True), "header": queue("jjm", holds), "cpu": queue("cpu", holds),
        "directPeer": queue("raw", sum(pick(r["raw"]) != pick(r["cpu"]) for r in rows), peer=True),
        "fixedDirect": queue("raw", fixed), "fixedJJM": queue("jjm", fixed, peer=True),
        "fixedDirectPeer": queue("raw", fixed, peer=True), "fixedCPU": queue("cpu", fixed),
    }
    decisions = {k: dict(correct=n-queues[q]["errors"], calls=0 if k == "cpu" else n)
                 for k, q in (("raw", "direct"), ("jjm", "jjm"), ("cpu", "cpu"))}
    if all("keyword" in r for r in rows):
        decisions["keyword"] = dict(correct=sum(r["keyword"] == r["label"] for r in rows), calls=0)
    routes = {}
    for k in ("raw", "jjm"):
        combined = [pick([(a+b)/2 for a, b in zip(r[k], r["cpu"], strict=True)]) for r in rows]
        decisions[k+"Blend"] = dict(correct=sum(y == r["label"] for y, r in zip(combined, rows)), calls=n)
        for threshold in (70, 90):
            route = [k if max(r["cpu"]) < threshold / 100 else "cpu" for r in rows]
            policy = k + str(threshold)
            routes[policy] = [pick(r[m]) for m, r in zip(route, rows, strict=True)]
            decisions[policy] = dict(
                correct=sum(y == r["label"] for y, r in zip(routes[policy], rows, strict=True)), calls=route.count(k))
    # Referred cases can change too. Direct JEV saw raw text and routed JEV saw the state header.
    changed = [(pick(r["raw"]), y, r["label"]) for r, y in zip(rows, routes["jjm70"], strict=True)]
    return dict(routeWins=sum(a != y == b for a, b, y in changed),
                routeLosses=sum(a == y != b for a, b, y in changed), total=n, incidents=len({(r["provider"], r["incident"]) for r in rows}),
                changes=sum(pick(r["raw"]) != pick(r["jjm"]) for r in rows),
                queues=queues, decisions=decisions)


def interval(rows, draws=5000):
    """Paired incident bootstrap. Recompute both queue sizes on every resampled batch."""
    by_incident = defaultdict(list)
    for i, r in enumerate(rows):
        by_incident[(r["provider"], r["incident"])].append(i)
    groups = list(by_incident.values())
    rng = random.Random(20261220)
    ranking = order(rows, "raw")
    missed = [pick(r["jjm"]) != r["label"] and r["gate"] == "pass" for r in rows]
    wrong = [pick(r["raw"]) != r["label"] for r in rows]
    held = [r["gate"] == "hold" for r in rows]
    deltas = []
    for _ in range(draws):
        counts = [0] * len(rows)
        for group in rng.choices(groups, k=len(groups)):
            for i in group:
                counts[i] += 1
        budget = sum(c for c, hold in zip(counts, held) if hold)
        diff = 0
        for i in ranking:
            skip = min(counts[i], budget)
            budget -= skip
            diff += wrong[i] * (counts[i] - skip) - missed[i] * counts[i]
        deltas.append(100 * diff / sum(counts))
    deltas.sort()
    return [round(deltas[int(q*(draws-1))], 2) for q in (.025, .975)]


def confirm_route(rows, stress=False):
    name = "external" if stress else "primary"
    proof = json.loads(MANIFEST.with_name(f"status-{name}-route.json").read_bytes())
    manifest = json.loads((EXTRA_MANIFEST if stress else MANIFEST).read_bytes())
    if (proof["threshold"], proof["digest"], proof["cases"]) != (0.70, DIGEST, manifest["test"]["digest"]):
        raise ValueError("Routing evidence does not match the protocol")
    for row, actual in zip(rows, proof["rows"], strict=True):
        called = max(row["cpu"]) < 0.70
        if actual != dict(selected=pick(row["jjm"] if called else row["cpu"]), calls=int(called)):
            raise ValueError("Live decisions differed from the simulated route")
    return proof


def study(rows, stress=False):
    groups = {"all": rows}
    if not stress:
        groups["other"] = [r for r in rows if r["provider"] != "Twilio"]
        groups["ambiguous"] = [r for r in rows if r["phaseWords"] != 1]
    groups.update({p: [r for r in rows if r["provider"] == p] for p in (EXTRA if stress else HOSTS)})
    return {k: analyze(v) for k, v in groups.items() if v}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("path", nargs="?", type=Path)
    args = parser.parse_args()
    batch = read_rows(args.path or (STRESS if args.stress else RESULTS), args.stress)
    print(json.dumps(dict(groups=study(batch, args.stress), fewerEscapesPer100=interval(batch)), indent=2))
