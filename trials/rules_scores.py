"""Reproduce the approval experiment without JEV or access to story text."""
from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path

from trials import rules_apply as engine, rules_draft as d
from trials.desk_cost import estimate
from trials.desk_data import PLAN
from trials.rules_calculator import write_calculator
from trials.rules_data import MANIFEST, split
from trials.rules_work import economics, sensitivity
from trials.verify_policy import choice, gap
from trials.verify_uncertainty import paired

BUDGET = 39
TERMS = PLAN["assumptions"]


def batch(tags, decision, seconds, budget=BUDGET, **settings):
    answers, order = decision["choices"], decision["order"]
    if (answers.keys() != tags.keys() or set(order) != tags.keys() or len(order) != len(tags)
            or not 0 <= budget <= len(tags)):
        raise ValueError("Every story needs a decision and a unique rank")
    flags = [int(answers[i] != tags[i]) for i in order]
    row = estimate(reviews=budget, caught=sum(flags[:budget]), escaped=sum(flags[budget:]),
                   machine_s=seconds, **(TERMS | settings))
    n = len(tags)
    row.update(hits=n-sum(flags), accuracy=1-sum(flags)/n, matches=n-row["unrepaired"],
               reviewed_accuracy=1-row["unrepaired"]/n)
    return row, flags


def compare(tags, base, after, measured, seconds, proposals, setup, history):
    before, _ = batch(tags, base, seconds[0])
    now, flags = batch(tags, after, seconds[1])
    a, b = after["choices"], base["choices"]
    changed = {i for i in tags if a[i] != b[i]}
    fixes = {i for i in changed if a[i] == tags[i]}
    losses = {i for i in changed if b[i] == tags[i]}
    inside = set(after["order"][:BUDGET])
    ci = paired(tags, a, after["order"], b, base["order"], set(), BUDGET)
    report = dict(batch=now, enabled=measured["ids"], triggered=len(measured["hits"]),
                  opened=len(measured["opened"]), conflicts=len(after["conflicts"]),
                  changed=len(changed), fixes=len(fixes), losses=len(losses),
                  other=len(changed-fixes-losses), new_outside=len(losses-inside),
                  fixed_outside=len(fixes-inside), paired=ci)
    report["first"] = economics(before, now, proposals, setup_s=setup+history)
    report["existing"] = economics(before, now, proposals, setup_s=setup)
    report["ten"] = economics(before, now, proposals, setup_s=setup+history, batches=10)
    report["approval"] = sensitivity(before, now, proposals, setup_s=setup+history)
    report["scenarios"] = {}
    for name, budget, rates in [
            ("no_review", 0, {}), ("double_review", 2*BUDGET, {}),
            ("perfect", BUDGET, dict(fix_rate=1, spoil_rate=0)),
            ("cheap", BUDGET, dict(downstream_s=60)), ("expensive", BUDGET, dict(downstream_s=600))]:
        x = batch(tags, base, seconds[0], budget, **rates)[0]
        y = batch(tags, after, seconds[1], budget, **rates)[0]
        report["scenarios"][name] = dict(reviewed_pp=100*(y["reviewed_accuracy"]-x["reviewed_accuracy"]),
                                         ongoing_serial_saved_s=x["serial_s"]-y["serial_s"])
    return report, dict(machine_s=seconds[1], flags=flags)


def assess(model, tags, draft, log, run, decisions):
    times = {name: sum(r[3] for r in rows)/1e9 for name, rows in log["groups"].items()}
    history = sum(times[name] for name in d.EARLY)
    setup = draft["setup_ns"]/1e9
    methods = run["paths"]
    seconds = {k: times["test"]+p["ns"]/1e9 for k, p in methods.items()}
    proposals = len(draft["rules"])
    selected = engine.selections(draft)
    inputs = dict(name=d.MODELS[model], proposals=proposals, screened=len(selected["screen"]),
                  balanced=len(selected["balance"]), setup_s=setup, history_s=history, paths={})
    base = decisions["base"]
    row, flags = batch(tags, base, seconds["base"])
    inputs["paths"]["base"] = dict(machine_s=seconds["base"], flags=flags)
    report = dict(titles_s=times, history_s=history, setup_s=setup, warm_s=log["warm_ns"]/1e9,
                  fit_s=log.get("fit_ns", 0)/1e9, proposals=proposals, paths={"base": dict(batch=row)})
    for k, result in decisions.items():
        if k != "base":
            report["paths"][k], inputs["paths"][k] = compare(
                tags, base, result, methods[k], (seconds["base"], seconds[k]), proposals, setup, history)
    screen = report["paths"]["screen"]
    report["passes"] = (screen["batch"]["matches"] > row["matches"]
                        and screen["ten"]["serial_saved_s"] > 0 and screen["new_outside"] == 0)
    # Individual effects can overlap and cannot be added to obtain the combined effect.
    triggers = methods["all"]["hits"]
    report["individual"] = {
        rule["id"]: engine.mine.count(engine.mine.Condition(**rule["condition"]),
                                     [i for i, ids in triggers if rule["id"] in ids], tags)
        for rule in draft["rules"]}
    return report, inputs


def write_rows(writer, model, tags, predictions, run, decisions):
    for key, result in decisions.items():
        matches = dict(run["paths"][key]["hits"])
        opened = set(run["paths"][key]["opened"])
        for rank, i in enumerate(result["order"], 1):
            w = predictions[i][2]
            writer.writerow([model, key, i, tags[i], choice(w), round(gap(w), 8), int(i in opened),
                             " ".join(matches.get(i, ())), int(i in result["conflicts"]),
                             result["choices"][i], rank, int(rank <= BUDGET)])


def study(manifest, materials):
    tags = {row[0]: row[1] for row in manifest["test"]}
    report = dict(n=len(tags), budget=BUDGET, assumptions=TERMS, models={})
    calculator = dict(n=len(tags), budget=BUDGET, models={})
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["model", "policy", "archive_id", "tag", "original", "gap", "body_opened",
                     "rule_ids", "conflict", "final", "rank", "in_review"])
    for model in d.MODELS:
        log, draft, run = materials[model]
        predictions = engine.inputs(model, manifest, log, draft)
        decisions = engine.replay(draft, log, predictions, run)
        report["models"][model], calculator["models"][model] = assess(
            model, tags, draft, log, run, decisions)
        write_rows(writer, model, tags, predictions, run, decisions)
    report["advance"] = report["models"]["jev"]["passes"]
    return report, calculator, buf.getvalue()


def custom(model, decisions, archive, material):
    """Score a human selection privately. Reject another model or a changed proposal."""
    log, draft, run = material
    manifest, _, groups, raw = split(archive)
    predictions = engine.inputs(model, manifest, log, draft)
    base = engine.replay(draft, log, predictions, run)["base"]
    ids = d.approved(draft, decisions)
    titles = {r[0]: r[2] for r in groups["test"]}
    measured, result = engine.apply(draft, predictions, titles, lambda i: raw[i-1]["text"], ids)
    if not ids:
        measured = run["paths"]["base"]
    tags = {r[0]: r[1] for r in manifest["test"]}
    history = sum(row[3] for name in d.EARLY for row in log["groups"][name])/1e9
    times = [(sum(r[3] for r in predictions.values()) + p["ns"])/1e9
             for p in (run["paths"]["base"], measured)]
    return compare(tags, base, result, measured, times, len(draft["rules"]),
                   draft["setup_ns"]/1e9, history)[0]


def materials():
    return {k: (d.read(d.LOGS[k]), d.read(d.DRAFTS[k]), d.read(engine.RUNS[k])) for k in d.MODELS}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("csv", "calculator", "report", "decisions", "archive"):
        cli.add_argument("--" + key, type=Path)
    cli.add_argument("--model", choices=d.MODELS)
    args = cli.parse_args()
    inputs = materials()
    if args.model or args.decisions or args.archive:
        if not (args.model and args.decisions and args.archive) or args.csv or args.calculator:
            cli.error("For a separate replay use --model, --archive, --decisions and optionally --report")
        report = custom(args.model, d.read(args.decisions), args.archive, inputs[args.model])
        print("Offline replay only", report["enabled"], report["batch"], report["first"])
    else:
        report, calculator, table = study(d.read(MANIFEST), inputs)
        if args.csv:
            with args.csv.open("x", encoding="utf8", newline="\n") as out:
                out.write(table)
        if args.calculator:
            write_calculator(args.calculator, calculator)
        print("Model, policy, raw hits, errors inside reviews, expected hits, ongoing serial min")
        for model, rows in report["models"].items():
            for key, path in rows["paths"].items():
                b = path["batch"]
                print(model, key, b["hits"], b["caught"], round(b["matches"], 2), round(b["serial_s"]/60, 2))
        print("Pass primary screen", report["advance"])
    if args.report:
        d.write(args.report, report)


if __name__ == "__main__":
    main()
