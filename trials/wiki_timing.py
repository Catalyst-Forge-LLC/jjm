"""Run the frozen, title-only transfer study. Only explicit private JEV endpoints are accepted."""
from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, perf_counter_ns

from jjm.compile import compile_criterion, render_state
from jjm.contract import load_request
from jjm.engine import evaluate
from jjm.profiles import load_profiles
from jjm.routing import route
from trials.news_timing import BELOW, CRITERION, ROOT, direct
from trials.paired import DIGEST, TAG, jev
from trials.wiki_data import PLAN, fingerprint, ordering, verified


def request(template, record):
    rid, day, title, _ = record
    state = dict(id=f"article-{rid}", observed_at=day.isoformat()+"T00:00:00Z",
                 revision=PLAN["archive"], content=title, evidence=[])
    return load_request(json.dumps(dict(template, request_id=f"wiki-{rid}", state=state)).encode())


def decide(mode, req, profiles):
    if mode in ("D", "H"):
        # Same transport, model check, timeout and question as JJM. Only D removes the header.
        adapter = profiles["jev"].adapter()
        deadline = monotonic() + req["timeout_ms"] / 1000

        def api(path, data):
            return adapter._call(path, deadline, data)

        jev(api)
        choice, calls = direct(api, req["state"]["content"] if mode == "D" else render_state(req["state"]))
        if monotonic() > deadline:
            raise TimeoutError("Late direct prediction")
        return choice, calls, None
    if mode in ("S", "J"):
        item = evaluate({**req, "profile_id": "cpu" if mode == "S" else "jev"}, profiles)["results"][0]
        if item["acceptance"]["status"] != "pass":
            raise RuntimeError(item["acceptance"]["reason_codes"])
        pred = item["prediction"]
        return pred["selected"], int(mode == "J"), pred["top_mass"] if mode == "S" else None
    if mode != "R":
        raise ValueError(mode)
    result = route(req, profiles, to="jev", below=BELOW)
    if result["status"] != "pass" or result["secondary_calls"] != int(result["primary_score"] < BELOW):
        raise RuntimeError(result["reason_codes"])
    return result["selected"], result["secondary_calls"], result["primary_score"]


def guard(adapter):
    def api(path, data):
        return adapter._call(path, monotonic()+15, data)
    jev(api)
    if any(m.get("digest") != DIGEST for m in api("/api/ps", None)["models"]):
        raise RuntimeError("Another model is loaded. Stop without switching models.")
    return api("/api/version", None)["version"]


def run(archive, host, stream):
    import sklearn

    train, test, manifest = verified(archive)
    template = json.loads((ROOT / "examples/routing/request.json").read_bytes())
    template.update(criteria=[CRITERION], scope_id="trial.wikinews", timeout_ms=PLAN["timeout_ms"])
    requests = [request(template, row) for row in test]
    output = dict(manifest=fingerprint(manifest), python=platform.python_version(),
                  sklearn=sklearn.__version__, system=platform.system(), runs=[])

    def checkpoint():
        # A stopped run remains inspectable but the audit will reject missing passes.
        stream.seek(0)
        json.dump(output, stream, allow_nan=False, separators=(",", ":"))
        stream.write("\n")
        stream.truncate()
        stream.flush()

    with TemporaryDirectory() as tmp:
        profile = Path(tmp) / "profiles.json"
        large = dict(id="jev", adapter="autotrust-jev", model=TAG, digest=DIGEST, endpoint=host)
        profile.write_text(json.dumps(dict(profiles=[dict(PLAN["small"], artifacts="heads"), large])))
        profiles = load_profiles(str(profile))
        adapter = profiles["cpu"].adapter()
        server = profiles["jev"].adapter()
        output["ollama"] = guard(server)
        t0 = perf_counter_ns()
        texts = [render_state({"content": r[2], "evidence": []}) for r in train]
        fit = adapter.fit(compile_criterion(CRITERION), texts, [r[3] for r in train],
                          label_source={"kind": "provider"}, promote=True)
        output.update(fit_ns=perf_counter_ns()-t0, fitted=fit.artifact["training"]["fit_count"])
        warm = request(template, train[0])
        t0 = perf_counter_ns()
        for mode in "SHRDJ":
            decide(mode, warm, profiles)
        output["warm_ns"] = perf_counter_ns()-t0
        print("fit", output["fitted"], "warm-up complete", flush=True)
        checkpoint()
        for rnd, modes in enumerate(PLAN["methods"]):
            indices = ordering(rnd)
            for mode in modes:
                if guard(server) != output["ollama"]:
                    raise RuntimeError("Server version changed")
                rows = []
                current = dict(round=rnd, method=mode, rows=rows)
                output["runs"].append(current)
                start = perf_counter_ns()
                try:
                    for i in indices:
                        tick = perf_counter_ns()
                        choice, calls, score = decide(mode, requests[i], profiles)
                        rows.append([test[i][0], choice, calls, score, perf_counter_ns()-tick])
                    current["ns"] = perf_counter_ns()-start
                    if guard(server) != output["ollama"]:
                        raise RuntimeError("Server version changed")
                except Exception as error:
                    current["failure"] = type(error).__name__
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
