"""Freeze a scope-bound rule packet from discovery and validation logs only."""
from __future__ import annotations

import argparse
from pathlib import Path
import json
from time import perf_counter_ns

from trials import rules_jev, rules_local, rules_mine as mine
from trials.rules_data import HERE, MANIFEST, fingerprint, first, split
from trials.rules_review import ACTIONS, write_review
from trials.verify_audit import check_row
from trials.verify_data import OPTIONS
from trials.verify_policy import KEYS, gap, ranked
from trials.verify_grid import DIGEST, RENDERING_DIGEST

EARLY = ("discovery", "validation")
MODELS = {"jev": "AutoTrust JEV", "cpu": "JJM small title classifier"}
LOGS = {k: HERE / f"rules-{k}.json" for k in MODELS}
DRAFTS = {k: HERE / f"rules-{k}-drafts.json" for k in MODELS}


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    with path.open("x", encoding="utf8", newline="\n") as out:
        json.dump(value, out, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        out.write("\n")


def early(model, log, manifest):
    """Can run before title collection finishes. Test predictions never enter discovery."""
    if (model not in MODELS or fingerprint(manifest) != rules_jev.FROZEN or "failure" in log
            or log["manifest"] != rules_jev.FROZEN or log["rendering"] != RENDERING_DIGEST):
        raise ValueError("Unexpected sample or log")
    if model == "cpu":
        rules_local.audit(log, manifest)
    elif log["model"] != DIGEST or not log["version"]:
        raise ValueError("Unrecognized JEV")
    return {name: {r[0]: check_row(row, r[0], 0)
                   for r, row in zip(manifest[name], log["groups"][name], strict=True)} for name in EARLY}


def scope(model, predictions):
    return fingerprint([rules_jev.FROZEN, RENDERING_DIGEST, model,
                        [[name, [[r[0], r[2]] for r in predictions[name].values()]] for name in EARLY]])


def seal(model, train, history, predictions, body):
    if set(history) != set(EARLY) or set(predictions) != set(EARLY):
        raise ValueError("Use only discovery and validation")
    for name in EARLY:
        if [r[0] for r in history[name]] != list(predictions[name]):
            raise ValueError("Mismatched historical decisions")
    start = perf_counter_ns()
    lexicon = mine.vocabulary(train, body)
    proposals, stats = mine.propose(history["discovery"], predictions["discovery"], body, lexicon)
    rules = mine.history(proposals, history, predictions, body, lexicon)
    elapsed = perf_counter_ns()-start
    payload = dict(model=model, scope=scope(model, predictions), stats=stats, rules=rules, lexicon=lexicon)
    return dict(payload, study=fingerprint(payload), setup_ns=elapsed)


def validate(draft, model, predictions):
    payload = {k: draft[k] for k in ("model", "scope", "stats", "rules", "lexicon")}
    if (draft["model"] != model or draft["scope"] != scope(model, predictions)
            or type(draft["setup_ns"]) is not int or draft["setup_ns"] <= 0
            or fingerprint(payload) != draft["study"]):
        raise ValueError("Rule scope, evidence or proposals changed")
    for j, r in enumerate(draft["rules"], 1):
        if (r["id"] != f"R{j:02d}" or r["screen"] is not mine.screening(r["validation"])
                or r["proposal"] != mine.Condition(**r["condition"]).describe()):
            raise ValueError("Draft differs from its conditions or simulated screen")


def approved(draft, decisions):
    """Reject an ambiguous import. A choice enables only a retrospective comparison."""
    if (type(decisions) is not dict or set(decisions) != {"study", "decisions"}
            or decisions["study"] != draft["study"] or type(decisions["decisions"]) is not list):
        raise ValueError("Decision file does not belong to this study")
    selected = []
    for r, item in zip(draft["rules"], decisions["decisions"], strict=True):
        if (type(item) is not dict or set(item) != {"id", "decision", "note"}
                or item["id"] != r["id"] or item["decision"] not in ACTIONS
                or type(item["note"]) is not str or len(item["note"]) > 500):
            raise ValueError("Expected one ordered, explicit choice for every known rule")
        if item["decision"] == "approve":
            selected.append(item["id"])
    return selected


def packet(draft, history, predictions, body):
    """Select examples within each period, showing losses and other misses first."""
    lexicon = draft["lexicon"]
    lists, cards = {}, []
    for rule in draft["rules"]:
        c = mine.Condition(**rule["condition"])
        if c.field and c.kind != "word":
            lists[OPTIONS[c.target]] = sorted(w for w, tag in lexicon.items() if tag == c.target)
        examples = []
        for name in EARLY:
            records = {i: (title, y) for i, _, title, y in history[name]}
            ids = rule["evidence"][name]
            for category in ("loss", "other", "fix"):
                def event(i):
                    y = records[i][1]
                    return "loss" if y == c.source else "fix" if y == c.target else "other"

                for i in [j for j in ids if event(j) == category][:2]:
                    title, y = records[i]
                    weights = predictions[name][i][2]
                    lead = first(body(i)) if c.field == "lead" else ""
                    terms = mine.words(lead or title) if c.field else set()
                    cues = [c.term] if c.term else sorted(w for w in terms if lexicon.get(w) == c.target)
                    examples.append(dict(title=title, tag=OPTIONS[y], choice=OPTIONS[c.source],
                                         period=name.title(), lead=lead, cues=cues, gap=gap(weights),
                                         runner=OPTIONS[KEYS[ranked(weights)[1]]]))
        cards.append({k: rule[k] for k in ("id", "proposal", *EARLY)} | dict(examples=examples))
    return dict(study=draft["study"], model=MODELS[draft["model"]], vocabulary=lists, rules=cards)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", required=True, choices=MODELS)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--log", type=Path)
    cli.add_argument("--out", type=Path)
    cli.add_argument("--review", type=Path)
    args = cli.parse_args()
    manifest, train, groups, raw = split(args.archive)
    log = read(args.log or LOGS[args.model])
    predictions = early(args.model, log, manifest)
    history = {name: groups[name] for name in EARLY}

    def body(i):
        return raw[i-1]["text"]

    draft = seal(args.model, train, history, predictions, body)
    validate(draft, args.model, predictions)
    if args.out:
        write(args.out, draft)
    elif read(DRAFTS[args.model])["study"] != draft["study"]:
        raise ValueError("Proposals changed")
    if args.review:
        write_review(args.review, packet(draft, history, predictions, body))
    print(args.model, draft["study"], draft["stats"], "setup", draft["setup_ns"]/1e9)
    for r in draft["rules"]:
        print(r["id"], r["proposal"], r["discovery"], r["validation"], r["screen"])


if __name__ == "__main__":
    main()
