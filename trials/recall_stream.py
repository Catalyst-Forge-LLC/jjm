"""Run a complete chronological simulation for each paired reviewer history."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from time import perf_counter_ns

from trials import feedback_features, feedback_run as run, feedback_stream as old, recall_data
from trials.feedback_human import review
from trials.feedback_learn import Feedback
from trials.recall_memory import MEMORY, POLICIES, Memory, controls
from trials.wiki_data import fingerprint

WINDOWS = {"june": "June · retrospective test", "repeat": "July–August · previous stream"}
RUNS = {k: run.HERE/f"recall-{k}.json" for k in WINDOWS}
FEATURES = run.HERE/"recall-features.json"
CPU = run.HERE/"recall-cpu.json"
JEV = run.HERE/"recall-jev.json"
KEYS = (*old.COUNT_KEYS, "drafts", "asks", "declines", "lag", "extra", "extra_wrong",
        "ask_items", "ask_queued", "cards", "pending_end", "ns")


def inputs(window, cpu=CPU, jev=JEV, features=FEATURES):
    if window == "repeat":
        source, tags, predictions, cues, vocab_ns = old.inputs("route")
    elif window == "june":
        manifest, data = run.read(recall_data.MANIFEST), run.read(features)
        cues = feedback_features.audit(data, manifest)
        logs = {"cpu": run.read(cpu), "jev": run.read(jev)}
        predictions = {k: run.audit(v, manifest, k, june=True) for k, v in logs.items()}
        source = dict(model="route", manifest=run.JUNE, features=fingerprint(data),
                      logs={k: fingerprint(v) for k, v in logs.items()})
        tags = {uid: tag for uid, tag, *_ in manifest["stream"]}
        vocab_ns = data["vocab_ns"]
    else:
        raise ValueError("Unknown time window")
    return source, tags, old.prepare(list(tags), predictions, "route", cues, vocab_ns)


def annotate(requests, history, events):
    """Only for inspection after the stream ends. Preserve what was visible when asking."""
    cases = {row[0]: row for row in history}
    retired = {tuple(e["rule"]): e["block"] for e in events if e["action"] == "retire"}
    impacts = defaultdict(lambda: [0, 0, 0])
    for _, _, original, answer, _, _, tag, applied, _ in history:
        for key in applied:
            stats = impacts[tuple(key)]
            stats[0] += 1
            stats[1] += answer == tag
            stats[2] += original == tag
    output = []
    for req in requests:
        uid = req["uid"]
        if uid is None:
            continue
        _, _, original, answer, queued, after, _, _, _ = cases[uid]
        key = tuple(req["rule"])
        output.append(dict(req, original=original, answer=answer, queued=queued, after=after,
                           retired=retired.get(key), impact=impacts[key] if req["accepted"] else None))
    return output


def replay(blocks, tags, seed, mode, budgets=None):
    """The evaluator owns tags. A policy sees the original predictions and past releases only."""
    if (mode in ("gap", "random")) != (budgets is not None):
        raise ValueError("A matched review arm requires the case-only check counts")
    agent = Memory(mode) if mode in MEMORY else None
    delayed = defaultdict(list)
    rows, journal = [], []
    for b, (stories, base_ns, feature_ns, _) in enumerate(blocks, 1):
        counts = dict.fromkeys(KEYS, 0)
        counts["n"] = len(stories)
        counts["active"] = len(agent.active) if agent else 0
        start = len(agent.requests) if agent else 0
        clock = perf_counter_ns()
        if agent:
            decisions = [agent.decide(s) for s in stories]
        else:
            decisions = controls(stories, mode, seed, budgets[b-1] if budgets is not None else 0)
        elapsed = perf_counter_ns()-clock
        # Score after all decisions are fixed, even when an early item triggered a request.
        feedback = []
        for source, a in zip(stories, decisions, strict=True):
            s = a.story
            y = tags[s.uid]
            result = review(s.uid, seed, y, a.answer, s.ranking, s.queued)
            if agent and s.queued:
                feedback.append(Feedback(a, result.after, result.edited, "review"))
            if agent and result.residual:
                delayed[b+2].append(Feedback(a, y, True, "repair"))
            extra = s.queued and not source.queued
            changed = a.answer != s.original
            lost = changed and y == s.original
            counts["correct"] += a.answer == y
            counts["after"] += result.after == y
            counts["reviews"] += s.queued
            counts["extra"] += extra
            counts["extra_wrong"] += extra and a.answer != y
            counts["edits"] += result.edited
            counts["residual"] += result.residual
            counts["review_fixes"] += result.fixed
            counts["review_spoils"] += result.spoiled
            counts["changed"] += changed
            counts["fixes"] += changed and y == a.answer
            counts["losses"] += lost
            counts["outside"] += not s.queued and a.answer != y
            counts["new_outside"] += not s.queued and lost
            counts["conflicts"] += a.conflict
            # Original queue membership matters when a case creates an extra check.
            journal.append([s.uid, b, s.original, a.answer, source.queued, result.after, y,
                            [list(r) for r in a.applied], a.conflict])
        if agent:
            due = delayed.pop(b, []) if len(stories) == old.WIDTH else []
            counts["returns"] = len(due)
            feedback.extend(due)
            clock = perf_counter_ns()
            counts["drafts"], counts["retired"] = agent.close(b, stories, feedback, final=b == len(blocks))
            elapsed += perf_counter_ns()-clock
            counts["pending_end"] = len(agent.pending)
            proposals = [r for r in agent.requests[start:] if r["accepted"] is not None]
            asked = {r["uid"] for r in proposals if r["uid"] is not None}
            counts["cards"] = len(agent.requests)-start-len(proposals)
            counts["proposals"] = len(proposals)
            counts["declines"] = sum(not r["accepted"] for r in proposals)
            counts["asks"] = sum(r["uid"] is not None for r in proposals)
            counts["lag"] = sum(r["lag"] for r in proposals)
            counts["ask_items"] = len(asked)
            counts["ask_queued"] = sum(s.uid in asked and s.queued for s in stories)
        counts["ns"] = base_ns + elapsed + (feature_ns if agent else 0)
        rows.append(counts)
    return rows, agent.events if agent else [], agent.requests if agent else [], journal


def paired(blocks, tags, seed, bridge=None):
    results = {}
    for mode in POLICIES:
        budget = None
        if mode in ("random", "gap"):
            budget = [r["extra"] for r in results["case"][0]]
        rows, events, requests, journal = replay(blocks, tags, seed, mode, budget)
        if mode == "wait":
            prev, prior, _, decisions = results["immediate"]
            if (journal != decisions or events != prior
                    or any(a["retired"] != z["retired"] for a, z in zip(prev, rows, strict=True))):
                raise ValueError("Waiting alone changed a decision or a rule history")
        if budget is not None and budget != [r["extra"] for r in rows]:
            raise ValueError("Unequal extra review counts")
        if bridge and mode in ("base", "immediate"):
            old_path = bridge["paths"]["guarded" if mode == "immediate" else "base"]
            totals = [sum(row[k] for row in rows) for k in old.COUNT_KEYS]
            if totals != old_path["seeds"][seed][:-1] or (
                    seed == 0 and journal != old_path["example"]["journal"]):
                raise ValueError("Baseline disagrees with the previous study")
        results[mode] = (rows, events, requests, journal)
    return results


def snapshot(result):
    rows, events, requests, journal = result
    return dict(blocks=[{k: v for k, v in r.items() if k != "ns"} for r in rows],
                events=events, requests=requests, journal=journal)


def study(window, material, *, seeds=old.SEEDS, progress=False):
    source, tags, blocks = material
    bridge = run.read(old.RUNS["route"]) if window == "repeat" else None
    paths = {k: dict(seeds=[], proof=[], sums=[Counter() for _ in blocks]) for k in POLICIES}
    for seed in range(seeds):
        results = paired(blocks, tags, seed, bridge)
        for mode, result in results.items():
            p, rows = paths[mode], result[0]
            p["seeds"].append([sum(r[k] for r in rows) for k in KEYS])
            snap = snapshot(result)
            p["proof"].append(fingerprint(snap))
            for total, r in zip(p["sums"], rows, strict=True):
                total.update(r)
            if seed == 0:
                p["example"] = snap
        if progress and (seed+1) % 50 == 0:
            print(window, seed+1, "paired histories complete", flush=True)
    return dict(window=window, sources=source, calls=sum(row[3] for row in blocks),
                seeds=seeds, fields=list(KEYS), paths=paths)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--window", required=True, choices=WINDOWS)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--cpu", type=Path, default=CPU)
    cli.add_argument("--jev", type=Path, default=JEV)
    cli.add_argument("--features", type=Path, default=FEATURES)
    args = cli.parse_args()
    if args.out.exists():
        cli.error("Choose a new output file")
    source = inputs(args.window, args.cpu, args.jev, args.features)
    record = study(args.window, source, progress=True)
    with args.out.open("x", encoding="utf8", newline="\n") as out:
        json.dump(record, out, separators=(",", ":"), allow_nan=False)
        out.write("\n")
