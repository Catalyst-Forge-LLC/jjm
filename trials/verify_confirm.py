"""Confirm gain selection in a single live batch with a fresh title pass and only 20 rereads."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter_ns

from trials import verify_grid as grid, verify_local as local
from trials.verify_audit import FIT_COUNTS, check_row
from trials.verify_data import fingerprint, passages, split
from trials.verify_fit import MODELS, read, validate
from trials.verify_policy import choose, review

CONFIRM = grid.HERE / "verify-confirm.json"


def local_digest(rows):
    return fingerprint([[i, line, r[2]] for i in sorted(rows) for line, r in sorted(rows[i].items())])


def planned(titles, features, models):
    selected, _, _ = choose("G", titles, features, models)
    pairs = [(i, selected[i]) for i in grid.order("repeat", 1, titles) if selected[i]]
    if len(pairs) != grid.BUDGET:
        raise ValueError("Unexpected reread count")
    return pairs


def execute(articles, raw, profiles, cpu, q, models, result):
    """Only this part runs on the batch clock. No alternate answers or tags."""
    result.update(titles=[], second=[])
    start = perf_counter_ns()
    for uid in grid.order("repeat", 0, articles):
        result["titles"].append(grid.call(profiles, "jev", q, articles[uid]))
    titles = {i: weights for i, _, weights, _ in result["titles"]}
    title_end = perf_counter_ns()
    result["title_ns"] = title_end-start
    rows = [local.local_rows(cpu, q, a, raw[a[0]-1]["text"]) for a in articles.values()]
    features = {i: {row[1]: row for row in values} for i, _, values in rows}
    pairs = planned(titles, features, models)
    answers = titles.copy()
    for uid, line in pairs:
        passage = dict(passages(raw[uid-1]["text"]))[line]
        row = grid.call(profiles, "jev", q, articles[uid], line, passage)
        result["second"].append(row)
        answers[uid] = row[2]
    _, ranking = review(models, titles, answers)
    result["risk"] = ranking["risk"]
    result["ns"] = perf_counter_ns()-start
    result["local_digest"] = local_digest(features)
    result["local_ns"] = sum(ns + sum(r[3] for r in values) for _, ns, values in rows)


def run(archive, host, saved, out):
    import sklearn

    validate(saved)
    manifest, train, _, test, raw = split(archive)
    grid.verify_inputs(manifest)
    articles = {r[0]: r[:3] for r in test}
    if saved["sources"]["sklearn"] != sklearn.__version__:
        raise ValueError("Unexpected local classifier version")
    version = saved["sources"]["server"]
    result = dict(manifest=grid.FROZEN, model=grid.DIGEST, version=version,
                  rendering=grid.RENDERING_DIGEST, coefficients=saved["model_digest"])
    try:
        with local.fitted(train, raw) as (cpu, q, fits, warm), grid.connection(host) as (profiles, server):
            result.update(fits=fits, local_warm_ns=warm)
            grid.check(server, version)
            result["warm_ns"] = grid.call(profiles, "jev", q, train[0][:3])[3]
            grid.check(server, version)
            print("Repeat warm-up complete", flush=True)
            execute(articles, raw, profiles, cpu, q, saved["models"], result)
            grid.check(server, version)
            print("Repeat", len(result["titles"]), len(result["second"]), result["ns"]/1e9, "s")
    except Exception as exc:
        result["failure"] = type(exc).__name__
        raise
    finally:
        json.dump(result, out, separators=(",", ":"), allow_nan=False)
        out.write("\n")


def audit(data, saved, features):
    validate(saved)
    if ("failure" in data or data["manifest"] != grid.FROZEN or data["model"] != grid.DIGEST
            or data["rendering"] != grid.RENDERING_DIGEST or data["version"] != saved["sources"]["server"]
            or data["coefficients"] != saved["model_digest"] or data["local_digest"] != local_digest(features)):
        raise ValueError("Repeat run or model identity changed")
    if data["fits"].keys() != FIT_COUNTS.keys() or any(
            (v["available"], v["fitted"]) != FIT_COUNTS[k] for k, v in data["fits"].items()):
        raise ValueError("Unexpected classifier fit")
    times = [data[k] for k in ("ns", "title_ns", "local_ns", "warm_ns", "local_warm_ns")]
    if not all(type(v) is int and v > 0 for v in times + [x["ns"] for x in data["fits"].values()]):
        raise ValueError("Invalid repeat timing")
    titles = {}
    for uid, row in zip(grid.order("repeat", 0, features), data["titles"], strict=True):
        titles[uid] = check_row(row, uid, 0)[2]
    answers = titles.copy()
    pairs = planned(titles, features, saved["models"])
    for (uid, line), row in zip(pairs, data["second"], strict=True):
        answers[uid] = check_row(row, uid, line)[2]
    _, ranking = review(saved["models"], titles, answers)
    if ranking["risk"] != data["risk"]:
        raise ValueError("Review order changed")
    if (data["title_ns"] < sum(r[3] for r in data["titles"])
            or data["ns"] < data["title_ns"] + data["local_ns"] + sum(r[3] for r in data["second"])):
        raise ValueError("Incomplete batch timing")
    return titles, answers, dict(pairs), ranking


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--ollama", required=True)
    cli.add_argument("--models", type=Path, default=MODELS)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    with args.out.open("x", encoding="utf8", newline="\n") as stream:
        run(args.archive, args.ollama, read(args.models), stream)
