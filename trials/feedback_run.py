"""Time the two unchanged title models. Neither sees human feedback or study tags."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from jjm.compile import RENDERING_DIGEST, compile_criterion, render_state
from jjm.contract import load_request
from jjm.profiles import load_profiles
from trials import feedback_data as source, news_timing as news, verify_grid as grid
from trials.evidence_run import predict
from trials.verify_audit import check_row
from trials.wiki_data import fingerprint

HERE = Path(__file__).parent
FROZEN = "c23418618a886f78ad2b1c31b8d3b5068aed0ee9b52a8650c311f8f87a0ef819"
LOGS = {m: HERE / f"feedback-{m}.json" for m in ("cpu", "jev")}
CPU = json.loads((news.ROOT / "examples/routing/profiles.json").read_bytes())["profiles"][0]


def read(path):
    return json.loads(path.read_bytes())


def template():
    base = read(news.ROOT / "examples/routing/request.json")
    return dict(base, criteria=[news.CRITERION], scope_id="trial.feedback", timeout_ms=180000)


JUNE = "5ac97e13e4655df000b6515dee7b7b31b0e748c3e7b554ad198286092eec6888"


def identity(manifest, model, *, june=False):
    expected = JUNE if june else FROZEN
    if model not in LOGS or fingerprint(manifest) != expected:
        raise ValueError("Unrecognized title model or sample")
    return dict(manifest=expected, rendering=RENDERING_DIGEST, question=fingerprint(template()),
                model=model, profile=grid.DIGEST if model == "jev" else fingerprint(CPU))


def call(profiles, model, q, uid, title):
    start = perf_counter_ns()
    obj = dict(q, request_id=f"story-{uid}", state=dict(q["state"], content=title))
    req = load_request(json.dumps(obj, allow_nan=False).encode())
    p = predict(profiles, model, req)
    w = [p["weights"][key] for key in news.OPTIONS]
    if list(news.OPTIONS)[w.index(max(w))] != p["selected"]:
        raise ValueError("Inconsistent decision")
    return [uid, 0, w, perf_counter_ns()-start]


def audit(data, manifest, model, *, june=False):
    fit_n, train_n = (14822, 18528) if june else (18406, 23008)
    if ("failure" in data or data["identity"] != identity(manifest, model, june=june)
            or not data["python"] or not data["version"]
            or type(data["warm_ns"]) is not int or data["warm_ns"] <= 0):
        raise ValueError("Changed title model, version, timing or partial run")
    if model == "cpu" and (type(data["fit_ns"]) is not int or data["fit_ns"] <= 0
                           or data["fitted"] != fit_n or manifest["train_n"] != train_n):
        raise ValueError("Wrong title fit")
    rows = {uid: check_row(r, uid, 0)
            for (uid, *_), r in zip(manifest["stream"], data["rows"], strict=True)}
    if len(rows) != len(data["rows"]):
        raise ValueError("Repeated title")
    return rows


def collect(archive, model, server, out, *, june=False):
    if june:
        from trials import recall_data as dataset
    else:
        dataset = source
    manifest, train, stream = dataset.split(archive)
    data = dict(identity=identity(manifest, model, june=june), python=platform.python_version(), rows=[])
    q = template()

    def save():
        out.seek(0)
        json.dump(data, out, allow_nan=False, separators=(",", ":"))
        out.write("\n")
        out.truncate()
        out.flush()

    def measure(profiles, check):
        check()
        data["warm_ns"] = call(profiles, model, q, *train[0][:2])[3]
        check()
        print("Warm", round(data["warm_ns"]/1e9, 2), flush=True)
        for n, (uid, title, *_) in enumerate(stream, 1):
            data["rows"].append(call(profiles, model, q, uid, title))
            if n % 100 == 0 or n == len(stream):
                check()
                save()
                print(model, n, round(sum(r[3] for r in data["rows"])/1e9, 2), flush=True)

    try:
        if model == "jev":
            with grid.connection(server) as (profiles, adapter):
                data["version"] = grid.guard(adapter)
                measure(profiles, lambda: grid.check(adapter, data["version"]))
        else:
            import sklearn

            data["version"] = sklearn.__version__
            with TemporaryDirectory() as tmp:
                p = Path(tmp) / "profile.json"
                p.write_text(json.dumps(dict(profiles=[dict(CPU, artifacts="heads")])), encoding="utf8")
                profiles = load_profiles(str(p))
                start = perf_counter_ns()
                texts = [render_state({"content": row[1], "evidence": []}) for row in train]
                fit = profiles["cpu"].adapter().fit(compile_criterion(news.CRITERION),
                          texts, [r[2] for r in train], label_source={"kind": "provider"}, promote=True)
                data.update(fit_ns=perf_counter_ns()-start, fitted=fit.artifact["training"]["fit_count"])
                print("Title fit", data["fitted"], data["fit_ns"]/1e9, flush=True)
                measure(profiles, lambda: None)
        audit(data, manifest, model, june=june)
        save()
    except Exception as exc:
        data["failure"] = type(exc).__name__
        save()
        raise


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", required=True, choices=LOGS)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--ollama")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--june", action="store_true", help="Use the earlier recall study split")
    args = cli.parse_args()
    if bool(args.ollama) != (args.model == "jev"):
        cli.error("Supply --ollama only for JEV")
    with args.out.open("x", encoding="utf8", newline="\n") as stream:
        collect(args.archive, args.model, args.ollama, stream, june=args.june)
