"""Score the single assistant-drafted tie-breaker separately from the mined rules."""
from __future__ import annotations

import argparse
from pathlib import Path

from trials import rules_apply as engine, rules_draft as d, rules_pair as pair
from trials.rules_data import MANIFEST, fingerprint, split
from trials.rules_review import write_review
from trials.rules_work import economics
from trials.rules_scores import BUDGET, batch, compare
from trials.verify_data import OPTIONS
from trials.verify_policy import choice, gap, KEYS, ranked

EXAMPLES = (14833, 18312, 18544, 17814)


def packet(manifest, rows, titles):
    history = pair.recurrent(manifest, rows)
    examples = []
    for name in d.EARLY:
        for uid, tag, *_ in manifest[name]:
            if uid in EXAMPLES:
                w = rows[name][uid][2]
                examples.append(dict(period=name.title(), title=titles[uid], choice=OPTIONS[choice(w)],
                                     tag=OPTIONS[tag], gap=gap(w), runner=OPTIONS[KEYS[ranked(w)[1]]]))
    return dict(**proposal(manifest, rows), model=d.MODELS["jev"],
                guide="JJM identified a recurring pair of sections. The assistant drafted the wording "
                      "using earlier examples. These examples show the ambiguity, including exceptions. "
                      "They do not validate this new wording.",
                rules=[dict(id="P01", proposal="When the two leading choices are Crime and law and "
                            "Politics and conflicts, reread the title with this instruction. " + pair.INSTRUCTION,
                            evidence_note=f"Disagreements between these sections accounted for "
                            f"{history['discovery']['pair']} of {history['discovery']['n']} discovery misses "
                            f"and {history['validation']['pair']} of {history['validation']['n']} validation misses. "
                            "Use this sheet to choose whether to replay that one simulation.",
                            examples=examples)])


def proposal(manifest, rows):
    return dict(study=fingerprint([d.scope("jev", rows), pair.INSTRUCTION, pair.PAIR,
                                   EXAMPLES, pair.recurrent(manifest, rows)]))


def score(manifest, log, run, data):
    rows = pair.rules_jev.audit(log, manifest)
    grid = rows["test"]
    if run["source"] != fingerprint(log):
        raise ValueError("Title baseline changed")
    results = pair.audit(data, log, manifest, rows)
    tags = {i: y for i, y, *_ in manifest["test"]}
    base = engine.decide(grid, {}, {i: [] for i in grid}, False)
    if fingerprint(base) != run["paths"]["base"]["signature"]:
        raise ValueError("Queue or original decisions changed")
    machine = (sum(row[3] for row in grid.values()) + run["paths"]["base"]["ns"])/1e9
    report = dict(history=data["history"], triggered=len(results["repeat"]),
                  base=batch(tags, base, machine)[0])
    history = sum(r[3] for group in d.EARLY for r in rows[group].values())/1e9
    choices = {}
    for mode, answers in results.items():
        updated = dict(base["choices"])
        updated.update({i: choice(row[2]) for i, row in answers.items()})
        choices[mode] = updated
        after = dict(base, choices=updated)
        instruction = mode == "instruction"
        seconds = machine + (sum(r[3] for r in answers.values())+data["route_ns"])/1e9
        measured = dict(ids=["P01"] if instruction else [], hits=list(answers), opened=[])
        stats, _ = compare(tags, base, after, measured, (machine, seconds), int(instruction),
                           data["find_ns"]/1e9 if instruction else 0, history if instruction else 0)
        report[mode] = stats
    report["decline"] = economics(report["base"], report["base"], 1,
                                  setup_s=history + data["find_ns"]/1e9)
    report["instruction_vs_repeat"] = dict(
        changed=sum(choices["repeat"][i] != choices["instruction"][i] for i in tags),
        fixes=sum(choices["repeat"][i] != y == choices["instruction"][i] for i, y in tags.items()),
        losses=sum(choices["repeat"][i] == y != choices["instruction"][i] for i, y in tags.items()))
    report["reviewed"] = BUDGET
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--log", type=Path, default=d.LOGS["jev"])
    cli.add_argument("--run", type=Path, default=engine.RUNS["jev"])
    cli.add_argument("--pair", type=Path, default=pair.LOG)
    for k in ("review", "archive", "decisions", "report"):
        cli.add_argument("--"+k, type=Path)
    args = cli.parse_args()
    m, log = d.read(MANIFEST), d.read(args.log)
    rows = pair.rules_jev.audit(log, m)
    if args.review:
        if not args.archive:
            cli.error("--review needs --archive")
        _, _, groups, _ = split(args.archive)
        titles = {r[0]: r[2] for k in d.EARLY for r in groups[k]}
        write_review(args.review, packet(m, rows, titles))
    result = score(m, log, d.read(args.run), d.read(args.pair))
    if args.decisions:
        approved = d.approved(dict(**proposal(m, rows), rules=[dict(id="P01")]), d.read(args.decisions))
        result = result["instruction"] if approved else dict(batch=result["base"], first=result["decline"])
        print("Offline replay only", approved, result["batch"], result["first"])
    else:
        print("Rereads", result["triggered"], result["instruction_vs_repeat"])
        for k in ("repeat", "instruction"):
            print(k, result[k]["batch"], "first", result[k]["first"])
    if args.report:
        d.write(args.report, result)
