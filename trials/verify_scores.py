"""Recompute the verification study offline. Study endpoints are fixed in verify-protocol.md."""
from __future__ import annotations

import argparse
import csv
import io
import json
from pathlib import Path

from trials import verify_confirm as confirm
from trials.desk_cost import break_even, sensitivity
from trials.desk_data import PLAN
from trials.verify_calculator import write_calculator
from trials.verify_data import split
from trials.verify_diagnostics import diagnostics
from trials.verify_fit import MODELS, load_trials, read, replay
from trials.verify_grid import BUDGET, GRID
from trials.verify_local import LOCAL
from trials.verify_policy import METHODS, choice, gap
from trials.verify_uncertainty import paired
from trials.verify_work import PRIORITY_EXTRA, cost, priority_ids


def scenario(wrong, order, priority, seconds, budget=BUDGET, **kwargs):
    row = cost(wrong, order, budget, priority, machine_s=seconds, **kwargs)
    row["matches"] = len(order) - row["unrepaired"]
    row["accuracy"] = row["matches"]/len(order)
    return row


def assess(labels, choices, ranking, priority, machine_s):
    if choices.keys() != labels.keys() or any(set(order) != labels.keys() for order in ranking.values()):
        raise ValueError("Every route and queue must cover the sample")
    wrong = {i for i, y in labels.items() if choices[i] != y}
    queues = {k: [[int(i in wrong), int(i in priority)] for i in order] for k, order in ranking.items()}
    counts = dict(wrong=len(wrong), machine_s=machine_s, queues=queues)
    scores = dict(hits=len(labels)-len(wrong), accuracy=1-len(wrong)/len(labels),
                  random_caught=BUDGET*len(wrong)/len(labels), machine_s=machine_s, queues={})
    for k, order in ranking.items():
        scores["queues"][k] = dict(
            flat=scenario(wrong, order, priority, machine_s),
            priority=scenario(wrong, order, priority, machine_s, extra=PRIORITY_EXTRA),
            perfect=scenario(wrong, order, priority, machine_s, fix_rate=1, spoil_rate=0))
    scores["none"] = scenario(wrong, list(labels), priority, machine_s, budget=0)
    return counts, scores


def evaluate(labels, paths, priority):
    inputs = dict(n=len(labels), budget=BUDGET, methods={})
    metrics = {}
    for k, p in paths.items():
        seconds = {stage: ns/1e9 for stage, ns in p["time_ns"].items()}
        row, scored = assess(labels, p["choices"], p["ranking"], priority, sum(p["time_ns"].values())/1e9)
        inputs["methods"][k] = dict(**row, name=METHODS[k], reads=len(p["opened"]), calls=p["calls"])
        metrics[k] = dict(**scored, stages_s=seconds, reads=len(p["opened"]), calls=p["calls"],
                          with_passage=sum(bool(line) for line in p["selected"].values()))
    return inputs, metrics


def comparisons(labels, paths, priority, metrics):
    out = {}
    for k, q, j, r, extra in [
            ("G", "risk", "T", "mixed", 0), ("G", "risk", "A", "mixed", 0),
            ("G", "risk", "C", "risk", 0), ("G", "risk", "G", "mixed", 0),
            ("G", "risk", "G", "gap", 0), ("G", "value", "G", "risk", PRIORITY_EXTRA),
            ("G", "risk", "T", "risk", 0), ("T", "risk", "T", "mixed", 0)]:
        name = f"{k}.{q}-{j}.{r}"
        a, b = paths[k], paths[j]
        ci = paired(labels, a["choices"], a["ranking"][q], b["choices"], b["ranking"][r],
                    priority, BUDGET, extra=extra)
        mode = "priority" if extra else "flat"
        sa, sb = metrics[k]["queues"][q][mode], metrics[j]["queues"][r][mode]
        saved = sb["serial_s"] - sa["serial_s"]
        diff = len(a["opened"]) - len(b["opened"])
        entry = dict(paired=ci, serial_saved_s=saved,
                     improves=saved > 0 and sa["matches"] >= sb["matches"],
                     retrieval_saved_s={str(delay): saved-diff*delay for delay in (0, .25, 1, 5)})
        if not extra:
            entry.update(break_even_s=break_even(sa, sb, serial=True),
                         repair=sensitivity(sa, sb, [0, 30, 60, 180, 600], serial=True))
        out[name] = entry
    return out


def confirmation(data, saved, local, grid, labels, paths, priority):
    titles, answers, selected, ranking = confirm.audit(data, saved, local)
    first = {i: choice(w) for i, w in titles.items()}
    final = {i: choice(w) for i, w in answers.items()}
    g = paths["G"]
    _, metrics = assess(labels, final, ranking, priority, data["ns"]/1e9)
    return dict(title_s=data["title_ns"]/1e9, local_s=data["local_ns"]/1e9,
                second_s=sum(r[3] for r in data["second"])/1e9, calls=len(titles)+len(selected),
                title_hits=sum(first[i] == y for i, y in labels.items()),
                title_changes=sum(first[i] != paths["T"]["choices"][i] for i in labels),
                title_weight_changes=sum(titles[i] != grid[i][0][2] for i in labels),
                new_story=sum(not g["selected"][i] for i in selected),
                same_passage=sum(g["selected"][i] == line for i, line in selected.items()),
                second_changes=sum(final[i] != choice(grid[i][line][2]) for i, line in selected.items()),
                final_changes=sum(final[i] != g["choices"][i] for i in labels),
                risk_overlap=len(set(ranking["risk"][:BUDGET]) & set(g["ranking"]["risk"][:BUDGET])),
                gain=sum(first[i] != y == final[i] for i, y in labels.items()),
                loss=sum(first[i] == y != final[i] for i, y in labels.items()), **metrics)


def overhead(grid_data, cpu_data, saved, repeat):
    out = {}
    for group in ("calibration", "test"):
        runs = [r for r in grid_data["runs"] if r["group"] == group]
        out[group] = dict(jev_calls=sum(len(r["rows"]) for r in runs),
                          jev_s=sum(r["ns"] for r in runs)/1e9,
                          local_s=sum(ns + sum(r[3] for r in rows) for _, ns, rows in cpu_data[group])/1e9)
    out.update(jev_warm_s=[grid_data["warm_ns"]/1e9, repeat["warm_ns"]/1e9], jev_warm_calls=3,
               local_warm_s=[cpu_data["warm_ns"]/1e9, repeat["local_warm_ns"]/1e9],
               fit_s=[sum(r["ns"] for r in item["fits"].values())/1e9 for item in (cpu_data, repeat)],
               calibrate_s=saved["fit_ns"]/1e9)
    return out


def summarize(trials, saved, repeat):
    paths = replay(trials, saved)
    manifest, grid_data, cpu_data, grid, local, _ = trials
    priority = priority_ids(paths["T"]["choices"])
    labels = {row[0]: row[1] for row in manifest["test"]}
    inputs, metrics = evaluate(labels, paths, priority)
    compare = comparisons(labels, paths, priority, metrics)
    screen = all(compare[f"G.risk-{k}.mixed"]["improves"] for k in "TA")
    result = dict(n=len(labels), budget=BUDGET, priority=len(priority),
                  assumptions=PLAN["assumptions"], priority_extra_s=PRIORITY_EXTRA,
                  metrics=metrics, comparisons=compare, advance=screen,
                  evidence=diagnostics(labels, grid["test"], paths),
                  repeat=confirmation(repeat, saved, local["test"], grid["test"], labels, paths, priority),
                  overhead=overhead(grid_data, cpu_data, saved, repeat))
    return result, inputs, paths


def decisions(manifest, grid, paths):
    """One row per article and policy with all four queue positions. No text."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["archive_id", "priority", "tag", "method", "body_open", "source_line",
                     "title_answer", "final_answer", "matched", "final_gap", "estimated_risk",
                     "mixed_rank", "gap_rank", "risk_rank", "value_rank", "selection_score"])
    priority = priority_ids(paths["T"]["choices"])
    queues = ("mixed", "gap", "risk", "value")
    for k, p in paths.items():
        ranks = {q: {i: j for j, i in enumerate(p["ranking"][q], 1)} for q in queues}
        for i, y, *_ in manifest["test"]:
            line = p["selected"][i]
            answer = p["choices"][i]
            score = p["scores"].get(i, {}).get(line)
            writer.writerow([i, int(i in priority), y, k, int(i in p["opened"]), line,
                             paths["T"]["choices"][i], answer, int(answer == y),
                             round(gap(grid[i][line][2]), 8), round(p["risks"][i], 8),
                             *(ranks[q][i] for q in queues), "" if score is None else round(score, 8)])
    return out.getvalue()


def compact(result):
    print("Path   Raw   Machine s | Queued errors     | Expected hits / serial min (mixed, gap, risk, value)")
    for k, v in result["metrics"].items():
        queues = [v["queues"][q]["flat"] for q in ("mixed", "gap", "risk", "value")]
        print(k, v["hits"], round(v["machine_s"], 2), [r["caught"] for r in queues],
              [(round(r["matches"], 2), round(r["serial_s"]/60, 2)) for r in queues])
    print("Evidence", result["evidence"]["pairs"], result["evidence"]["hindsight"])
    print("Advance", result["advance"])
    print("Live", result["repeat"]["hits"], "matches", result["repeat"]["machine_s"], "seconds")


def write(path, content):
    with path.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(content)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key, path in (("grid", GRID), ("local", LOCAL), ("models", MODELS), ("confirm", confirm.CONFIRM)):
        cli.add_argument("--" + key, type=Path, default=path)
    for key in ("report", "csv", "calculator", "cases", "archive"):
        cli.add_argument("--" + key, type=Path)
    a = cli.parse_args()
    if bool(a.cases) != bool(a.archive):
        cli.error("Supply both --archive and --cases to build a private evidence viewer")
    trials = load_trials(a.grid, a.local)
    result, inputs, paths = summarize(trials, read(a.models), read(a.confirm))
    compact(result)
    if a.report:
        write(a.report, json.dumps(result, indent=2, allow_nan=False) + "\n")
    if a.csv:
        write(a.csv, decisions(trials[0], trials[3]["test"], paths))
    if a.calculator:
        write_calculator(a.calculator, inputs)
    if a.cases:
        from trials.verify_cases import write_cases

        manifest, _, _, _, raw = split(a.archive)
        write_cases(a.cases, raw, manifest, trials[3]["test"], paths)
