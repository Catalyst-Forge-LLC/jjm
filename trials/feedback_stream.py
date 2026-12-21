"""Commit a whole block, simulate its reviewers, then release feedback to the learner."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from time import perf_counter_ns

from trials import feedback_features, feedback_run as run
from trials.feedback_data import MANIFEST
from trials.feedback_human import review
from trials.feedback_learn import Feedback, KEYS, Learner, POLICIES, Story, signals
from trials.news_timing import BELOW
from trials.wiki_data import fingerprint

SEEDS = 200
WIDTH = 50
MODELS = {"cpu": "Small classifier", "jev": "AutoTrust JEV", "route": "JJM routing at 0.70"}
FEATURES = run.HERE / "feedback-features.json"
RUNS = {name: run.HERE / f"feedback-{name}-stream.json" for name in MODELS}
COUNT_KEYS = ("n", "correct", "after", "reviews", "edits", "residual", "proposals", "retired",
              "active", "changed", "fixes", "losses", "conflicts", "outside", "new_outside",
              "review_fixes", "review_spoils", "returns")


def inputs(model, features=FEATURES, cpu=run.LOGS["cpu"], jev=run.LOGS["jev"]):
    manifest = run.read(MANIFEST)
    feature_data = run.read(features)
    cues = feedback_features.audit(feature_data, manifest)
    logs, predictions = {}, {}
    for name, path in (("cpu", cpu), ("jev", jev)):
        if model in (name, "route"):
            logs[name] = run.read(path)
            predictions[name] = run.audit(logs[name], manifest, name)
    sources = dict(model=model, manifest=run.FROZEN, features=fingerprint(feature_data),
                   logs={k: fingerprint(v) for k, v in logs.items()})
    tags = {i: y for i, y, *_ in manifest["stream"]}
    return sources, tags, predictions, cues, feature_data["vocab_ns"]


def prepare(ids, predictions, model, cues, vocab_ns):
    """Time label-free scoring, queueing and eligible feature extraction once for paired replays."""
    blocks = []
    for start in range(0, len(ids), WIDTH):
        uids = ids[start:start+WIDTH]
        number = len(blocks)+1
        ns, calls, ranks, gaps = 0, 0, {}, {}
        tick = perf_counter_ns()
        for i in uids:
            if model in ("cpu", "route"):
                row = predictions["cpu"][i]
                ns += row[3]
            if model == "jev" or model == "route" and max(row[2]) < BELOW:
                row = predictions["jev"][i]
                ns += row[3]
                calls += 1
            weights = dict(zip(KEYS, row[2], strict=True))
            ranks[i] = tuple(sorted(KEYS, key=weights.get, reverse=True))
            first, second = ranks[i][:2]
            gaps[i] = weights[first]-weights[second]
        queued = set(sorted(uids, key=lambda i: (gaps[i], i))[:round(len(uids)*.10)])
        ns += perf_counter_ns()-tick
        tick = perf_counter_ns()
        stories = tuple(Story(i, number, ranks[i], gaps[i], i in queued,
                               tuple(signals(ranks[i], gaps[i], cues[i][1], cues[i][2]))) for i in uids)
        extra = perf_counter_ns()-tick + sum(cues[i][3] for i in uids) + (vocab_ns if start == 0 else 0)
        blocks.append((stories, ns, extra, calls))
    return blocks


def simulate(blocks, tags, seed, policy, *, trace=False):
    """Tags reside in this evaluator. A learner gets only Story and released Feedback records."""
    agent = Learner(policy)
    scheduled = defaultdict(list)
    results, journal = [], []
    for number, (stories, base_ns, feature_ns, _) in enumerate(blocks, 1):
        active = len(agent.active)
        tick = perf_counter_ns()
        decisions = [agent.decide(s) for s in stories]
        elapsed = perf_counter_ns()-tick
        feedback = []
        counts = dict.fromkeys(COUNT_KEYS, 0)
        counts.update(n=len(stories), active=active)
        for action in decisions:
            s = action.story
            y = tags[s.uid]
            out = review(s.uid, seed, y, action.answer, s.ranking, s.queued)
            if s.queued:
                feedback.append(Feedback(action, out.after, out.edited, "review"))
            if out.residual and policy not in ("limited", "base"):
                scheduled[number+2].append(Feedback(action, y, True, "repair"))
            changed = s.original != action.answer
            spoiled = changed and s.original == y
            counts["correct"] += action.answer == y
            counts["after"] += out.after == y
            counts["reviews"] += s.queued
            counts["edits"] += out.edited
            counts["residual"] += out.residual
            counts["review_fixes"] += out.fixed
            counts["review_spoils"] += out.spoiled
            counts["changed"] += changed
            counts["fixes"] += changed and action.answer == y
            counts["losses"] += spoiled
            counts["conflicts"] += action.conflict
            counts["outside"] += not s.queued and action.answer != y
            counts["new_outside"] += not s.queued and spoiled
            if trace:
                journal.append([s.uid, number, s.original, action.answer, s.queued, out.after, y,
                                [list(r) for r in action.applied], action.conflict])
        # A final partial block does not complete the two-block delay.
        due = scheduled.pop(number, []) if len(stories) == WIDTH else []
        counts["returns"] = len(due)
        feedback.extend(due)
        tick = perf_counter_ns()
        counts["proposals"], counts["retired"] = agent.close(
            number, stories, feedback, final=number == len(blocks))
        elapsed += perf_counter_ns()-tick
        counts["ns"] = base_ns + elapsed + (feature_ns if policy != "base" else 0)
        results.append(counts)
    return results, agent.events, journal


def measure(blocks, tags, seed, policy):
    counts, events, journal = simulate(blocks, tags, seed, policy, trace=seed == 0)
    totals = [sum(row[k] for row in counts) for k in (*COUNT_KEYS, "ns")]
    return totals, counts, events, journal


def summarize(blocks, tags, seeds=SEEDS, *, progress=False):
    """Keep paired histories, one fully traceable path and mean block counts."""
    paths = {}
    for name in POLICIES:
        by_seed = []
        sums = [Counter() for _ in blocks]
        events_by_rule = Counter()
        retirements = Counter()
        promoted_at = Counter()
        for seed in range(seeds):
            totals, counts, events, journal = measure(blocks, tags, seed, name)
            if seed == 0:
                example = dict(blocks=counts, events=events, journal=journal)
            for total, row in zip(sums, counts, strict=True):
                total.update(row)
            for event in events:
                key = tuple(event["rule"])
                if event["action"] == "promote":
                    events_by_rule[key] += 1
                    promoted_at[key] += event["block"]
                else:
                    retirements[key] += 1
            by_seed.append(totals)
        frequencies = [[list(k), n, retirements[k], promoted_at[k]]
                       for k, n in sorted(events_by_rule.items(), key=lambda pair: (-pair[1], pair[0]))]
        paths[name] = dict(seeds=by_seed, sums=[dict(row) for row in sums], example=example,
                           frequency=frequencies)
        if progress:
            print("Completed", name, seeds, "paired histories", flush=True)
    return paths


def run_study(material, *, progress=False):
    sources, tags, predictions, cues, vocab_ns = material
    blocks = prepare(list(tags), predictions, sources["model"], cues, vocab_ns)
    paths = summarize(blocks, tags, progress=progress)
    return dict(sources=sources, seeds=SEEDS, fields=[*COUNT_KEYS, "ns"],
                timing=[[b, f, n] for _, b, f, n in blocks], paths=paths)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", choices=MODELS, required=True)
    cli.add_argument("--features", type=Path, default=FEATURES)
    cli.add_argument("--cpu", type=Path, default=run.LOGS["cpu"])
    cli.add_argument("--jev", type=Path, default=run.LOGS["jev"])
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    data = run_study(inputs(args.model, args.features, args.cpu, args.jev), progress=True)
    with args.out.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(data, stream, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
