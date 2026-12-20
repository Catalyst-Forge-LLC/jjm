"""Run all six predeclared strategies without looking at their test labels."""
from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from jjm.compile import compile_criterion, render_state
from jjm.engine import evaluate
from jjm.profiles import load_profiles
from jjm.routing import route
from trials.desk_data import SCHEDULE, content, fingerprint, order, scenario
from trials.news_timing import BELOW, CRITERION, ROOT
from trials.paired import DIGEST, TAG
from trials.wiki_data import PLAN
from trials.wiki_timing import guard, request


def decide(mode, req, profiles):
    if mode in ("R", "L"):
        result = route(req, profiles, to="jev", below=BELOW)
        if result["status"] != "pass" or result["secondary_calls"] != int(result["primary_score"] < BELOW):
            raise RuntimeError(result["reason_codes"])
        calls, score = result["secondary_calls"], result["primary_score"]
        envelope = result["secondary"] if calls else result["primary"]
    elif mode in ("H", "E", "S", "C"):
        calls, score = int(mode in ("H", "E")), None
        envelope = evaluate({**req, "profile_id": "jev" if calls else "cpu"}, profiles)
    else:
        raise ValueError("Unknown strategy")
    item = envelope["results"][0]
    if item["acceptance"]["status"] != "pass" or item["provenance"]["runtime"]["adapter_calls"] != 1:
        raise RuntimeError(item["acceptance"]["reason_codes"])
    pred = item["prediction"]
    return pred["selected"], calls, pred["margin"], pred["top_mass"], score


def run(archive, host, stream):
    import sklearn

    manifest, train, test, leads = scenario(archive)
    template = json.loads((ROOT / "examples/routing/request.json").read_bytes())
    template.update(criteria=[CRITERION], scope_id="trial.desk", timeout_ms=PLAN["timeout_ms"])
    output = dict(manifest=fingerprint(manifest), python=platform.python_version(),
                  sklearn=sklearn.__version__, system=platform.system(), fits={}, runs=[])

    def checkpoint():
        stream.seek(0)
        json.dump(output, stream, allow_nan=False, separators=(",", ":"))
        stream.write("\n")
        stream.truncate()
        stream.flush()

    with TemporaryDirectory() as tmp:
        configs, inputs, warm = {}, {}, {}
        for view in ("title", "context"):
            def transform(row):
                uid, day, title, label = row
                return uid, day, content(title, leads[uid] if view == "context" else ""), label

            profile = Path(tmp) / (view + ".json")
            large = dict(id="jev", adapter="autotrust-jev", model=TAG, digest=DIGEST, endpoint=host)
            profile.write_text(json.dumps(dict(profiles=[dict(PLAN["small"], artifacts=view), large])))
            configs[view] = load_profiles(str(profile))
            adapter = configs[view]["cpu"].adapter()
            start = perf_counter_ns()
            texts = [render_state({"content": transform(row)[2], "evidence": []}) for row in train]
            fit = adapter.fit(compile_criterion(CRITERION), texts, [r[3] for r in train],
                              label_source={"kind": "provider"}, promote=True)
            output["fits"][view] = dict(ns=perf_counter_ns()-start, fitted=fit.artifact["training"]["fit_count"])
            inputs[view] = [request(template, transform(r)) for r in test]
            warm[view] = request(template, transform(train[0]))

        server = configs["title"]["jev"].adapter()
        output["ollama"] = guard(server)
        start = perf_counter_ns()
        for mode in SCHEDULE[0]:
            view = "title" if mode in "SHR" else "context"
            decide(mode, warm[view], configs[view])
        output["warm_ns"] = perf_counter_ns()-start
        checkpoint()
        print("Fit and warm-up complete", flush=True)
        for rnd, modes in enumerate(SCHEDULE):
            indices = order(rnd)
            for mode in modes:
                view = "title" if mode in "SHR" else "context"
                if guard(server) != output["ollama"]:
                    raise RuntimeError("Server version changed")
                rows = []
                current = dict(round=rnd, method=mode, rows=rows)
                output["runs"].append(current)
                start = perf_counter_ns()
                try:
                    for i in indices:
                        tick = perf_counter_ns()
                        result = decide(mode, inputs[view][i], configs[view])
                        rows.append([test[i][0], *result, perf_counter_ns()-tick])
                    current["ns"] = perf_counter_ns()-start
                    if guard(server) != output["ollama"]:
                        raise RuntimeError("Server version changed")
                except Exception as exc:
                    current["failure"] = type(exc).__name__
                    checkpoint()
                    raise
                checkpoint()
                print(rnd, mode, round(current["ns"]/1e9, 3), "s", sum(r[2] for r in rows), "calls", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--ollama", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with args.out.open("x", encoding="utf8", newline="\n") as out:
        run(args.archive, args.ollama, out)
