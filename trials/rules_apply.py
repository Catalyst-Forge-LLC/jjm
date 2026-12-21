"""Apply sealed exceptions without exposing any test tags. Store only matches and timings."""
from __future__ import annotations

import argparse
from pathlib import Path
from time import perf_counter_ns

from trials import rules_draft as d, rules_jev, rules_local, rules_mine as mine
from trials.rules_data import HERE, fingerprint, split
from trials.verify_policy import choice, gap

RUNS = {k: HERE / f"rules-{k}-run.json" for k in d.MODELS}


def balanced(v):
    """Exploratory only, frozen after CPU validation. See rules-sensitivity.md."""
    return v["fixes"] >= 2 and 2*v["fixes"] > v["n"] and v["fixes"] >= 3*v["losses"]


def selections(draft):
    return dict(base=[], all=[r["id"] for r in draft["rules"]],
                screen=[r["id"] for r in draft["rules"] if r["screen"]],
                alert=[r["id"] for r in draft["rules"] if r["screen"]],
                balance=[r["id"] for r in draft["rules"] if balanced(r["validation"])])


def conditions(draft, ids):
    rules = {r["id"]: mine.Condition(**r["condition"]) for r in draft["rules"] if r["id"] in ids}
    if list(rules) != ids:
        raise ValueError("Unknown, duplicate or unordered rule selection")
    return rules


def decide(predictions, rules, hits, alert):
    """An alert can reorder inspections but cannot change an answer."""
    choices, conflicts = {}, []
    for uid, row in predictions.items():
        src = choice(row[2])
        proposed = mine.resolve(src, rules, hits[uid])
        if hits[uid] and proposed == src:
            conflicts.append(uid)
        choices[uid] = src if alert else proposed
    order = sorted(predictions, key=lambda i: (alert and not hits[i], gap(predictions[i][2]), i))
    return dict(choices=choices, conflicts=conflicts, order=order)


def apply(draft, predictions, titles, body, ids, alert=False):
    """One warm application pass including lazy extraction and review ordering."""
    if predictions.keys() != titles.keys():
        raise ValueError("Missing title or prediction")
    start = perf_counter_ns()
    rules = conditions(draft, ids)
    hits = {i: [] for i in titles}
    opened = []
    if rules:
        for uid, title in titles.items():
            hits[uid], used = mine.matching(rules, predictions[uid][2], title, lambda: body(uid),
                                            draft["lexicon"])
            if used:
                opened.append(uid)
    decision = decide(predictions, rules, hits, alert)
    elapsed = perf_counter_ns() - start
    record = dict(ids=ids, hits=[[i, v] for i, v in hits.items() if v], opened=opened,
                  signature=fingerprint(decision), ns=elapsed)
    return record, decision


def inputs(model, manifest, log, draft):
    if model not in d.MODELS or fingerprint(manifest) != rules_jev.FROZEN:
        raise ValueError("Invalid model or manifest")
    audit = rules_jev.audit if model == "jev" else rules_local.audit
    rows = audit(log, manifest)
    d.validate(draft, model, rows)
    return rows["test"]


def run(draft, log, predictions, titles, body):
    paths, completed = {}, {}
    for key, ids in selections(draft).items():
        # Identical paths share their clock, including the case of an empty screen.
        alert = key == "alert" and bool(ids)
        cache = (tuple(ids), alert)
        if cache not in completed:
            completed[cache] = apply(draft, predictions, titles, body, ids, alert)[0]
        paths[key] = completed[cache]
    return dict(study=draft["study"], source=fingerprint(log), paths=paths)


def replay(draft, log, predictions, measured):
    """Reconstruct decisions and queues from the matched rule IDs, with no title text."""
    if (measured["source"] != fingerprint(log) or measured["study"] != draft["study"]
            or measured["paths"].keys() != selections(draft).keys()):
        raise ValueError("Unexpected rule measurements")
    decisions = {}
    full = {}
    for key, ids in selections(draft).items():
        record = measured["paths"][key]
        if record["ids"] != ids or type(record["ns"]) is not int or record["ns"] <= 0:
            raise ValueError("Policy or timer changed")
        opened = record["opened"]
        if (any(type(i) is not int or i not in predictions for i in opened)
                or len(set(opened)) != len(opened)):
            raise ValueError("Invalid article access log")
        rules = conditions(draft, ids)
        hits = {i: [] for i in predictions}
        for uid, found in record["hits"]:
            if (type(uid) is not int or uid not in predictions or hits[uid] or not found
                    or found != [r for r in ids if r in found]
                    or any(rules[r].source != choice(predictions[uid][2]) for r in found)
                    or any(rules[r].field == "lead" for r in found) and uid not in opened):
                raise ValueError("Unexpected rule match")
            hits[uid] = found
        expected = [i for i, row in predictions.items()
                    if any(r.field == "lead" and eligible(r, row[2]) for r in rules.values())]
        if opened != expected:
            raise ValueError("Body accesses differ from the enabled predicates")
        if key == "all":
            full = hits
        elif key != "base" and any(hits[i] != [r for r in full[i] if r in ids] for i in hits):
            raise ValueError("Rule coverage changed between policies")
        result = decide(predictions, rules, hits, key == "alert")
        if fingerprint(result) != record["signature"]:
            raise ValueError("Decision or queue drift")
        decisions[key] = result
    return decisions


def eligible(rule, weights):
    src, runner, close = mine.facts(weights)
    return (src == rule.source and (not rule.close or close)
            and (not rule.kind.startswith("runner") or runner == rule.target))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", choices=d.MODELS, required=True)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--log", type=Path)
    cli.add_argument("--draft", type=Path)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    manifest, _, groups, raw = split(args.archive)
    draft, log = d.read(args.draft or d.DRAFTS[args.model]), d.read(args.log or d.LOGS[args.model])
    predictions = inputs(args.model, manifest, log, draft)
    titles = {r[0]: r[2] for r in groups["test"]}
    result = run(draft, log, predictions, titles, lambda i: raw[i-1]["text"])
    replay(draft, log, predictions, result)
    if args.out:
        d.write(args.out, result)
    else:
        saved = d.read(RUNS[args.model])
        replay(draft, log, predictions, saved)
        for k, p in result["paths"].items():
            if p | {"ns": saved["paths"][k]["ns"]} != saved["paths"][k]:
                raise ValueError("Fresh rule application differs")
    print(args.model, "Verified all paths on", len(predictions), "stories")


if __name__ == "__main__":
    main()
