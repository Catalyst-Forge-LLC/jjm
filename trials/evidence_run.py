"""Measure JJM evidence acquisition, passage ranking, final decisions and queue creation."""
from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import NamedTuple

from jjm.compile import compile_criterion, render_state
from jjm.engine import evaluate
from jjm.profiles import load_profiles
from trials import desk_data, desk_scores
from trials.evidence_data import PLAN, SCHEDULE, fingerprint, order, passages, split
from trials.news_timing import BELOW, CRITERION, OPTIONS, ROOT
from trials.paired import DIGEST, TAG
from trials.wiki_timing import guard, request

PASSES = [(rnd, m) for rnd, methods in enumerate(SCHEDULE) for m in methods] + [(0, "X")]


class Decision(NamedTuple):
    uid: int
    choice: str
    margin: float
    top: float
    calls: int
    first: str | None
    second: str | None
    primary: float | None
    primary_margin: float | None
    line: int
    gaps: list[float]
    selection_ns: int
    elapsed_ns: int


def random_line(uid, lines):
    return min(lines, key=lambda line: fingerprint(["random-passage", uid, line]))


def predict(profiles, profile, req):
    item = evaluate({**req, "profile_id": profile}, profiles)["results"][0]
    if item["acceptance"]["status"] != "pass" or item["provenance"]["runtime"]["adapter_calls"] != 1:
        raise RuntimeError(item["acceptance"]["reason_codes"])
    return item["prediction"]


def decide(method, article, read, infer):
    """No reference label or other article is available to the policy."""
    start = perf_counter_ns()
    uid, day, title = article
    first = second = primary = primary_margin = None
    if method in "PAFR":
        small = infer("cpu", title)
        weights = small["weights"]
        first, second = sorted(OPTIONS, key=weights.__getitem__, reverse=True)[:2]
        primary, primary_margin = small["top_mass"], small["margin"]
        if first != small["selected"]:
            raise ValueError("Title option order changed")

    line, excerpt, gaps = 0, "", []
    if method in "LPX" or (method in "AFR" and primary < BELOW):
        candidates = passages(read(), 1) if method in "LF" else passages(read())
        if not candidates:
            raise ValueError("Missing source evidence")
        if method in "PAR":
            for _, text in candidates:
                weights = infer("passage", text)["weights"]
                gaps.append(abs(weights[first] - weights[second]))
            line, excerpt = candidates[gaps.index(max(gaps))]
        elif method == "X":
            lookup = dict(candidates)
            line = random_line(uid, lookup)
            excerpt = lookup[line]
        else:
            line, excerpt = candidates[0]

    selected = perf_counter_ns()
    calls = int(method != "R" or line != 0)
    final = infer("jev", desk_data.content(title, excerpt)) if calls else small
    end = perf_counter_ns()
    return Decision(uid, final["selected"], final["margin"], final["top_mass"], calls,
                    first, second, primary, primary_margin, line, gaps, selected-start, end-start)


def run(archive, host, out):
    import sklearn

    manifest, train, test, raw = split(archive)
    template = json.loads((ROOT / "examples/routing/request.json").read_bytes())
    template.update(criteria=[CRITERION], scope_id="trial.evidence", timeout_ms=PLAN["source"]["timeout_ms"])
    data = dict(manifest=fingerprint(manifest), model=DIGEST, python=platform.python_version(),
                system=platform.system(), sklearn=sklearn.__version__, fits={}, runs=[])

    def save():
        out.seek(0)
        json.dump(data, out, allow_nan=False, separators=(",", ":"))
        out.write("\n")
        out.truncate()
        out.flush()

    with TemporaryDirectory() as directory:
        profile = Path(directory) / "profiles.json"
        cpu = PLAN["source"]["small"]
        jev = dict(id="jev", adapter="autotrust-jev", model=TAG, digest=DIGEST, endpoint=host)
        profile.write_text(json.dumps(dict(profiles=[dict(cpu, artifacts="title"),
                    dict(cpu, id="passage", artifacts="passage"), jev])))
        profiles = load_profiles(str(profile))
        server = profiles["jev"].adapter()
        data["ollama"] = guard(server)
        compiled = compile_criterion(CRITERION)
        for name in ("cpu", "passage"):
            adapter = profiles[name].adapter()
            tick = perf_counter_ns()
            texts = []
            for uid, _, title, _ in train:
                text = title if name == "cpu" else desk_data.lead(raw[uid-1]["text"]) or title
                texts.append(render_state({"content": text, "evidence": []}))
            fit = adapter.fit(compiled, texts, [r[3] for r in train],
                              label_source={"kind": "provider"}, promote=True)
            data["fits"][name] = dict(ns=perf_counter_ns()-tick, fitted=fit.artifact["training"]["fit_count"])

        def one(method, article):
            uid, day, _ = article

            def infer(name, text):
                req = request(template, (uid, day, text, None))
                return predict(profiles, name, req)

            return decide(method, article, lambda: raw[uid-1]["text"], infer)

        examples = {row[0]: row[:3] for row in test}
        early = next(row[:3] for row in train if desk_data.lead(raw[row[0]-1]["text"]))
        tick = perf_counter_ns()
        for method in SCHEDULE[0] + "X":
            one(method, early)
        data["warm_ns"] = perf_counter_ns()-tick
        save()
        print("Fits and warm-up complete", flush=True)
        for rnd, method in PASSES:
            ids = order(rnd, examples)
            if guard(server) != data["ollama"]:
                raise RuntimeError("Server version changed")
            rows = []
            current = dict(round=rnd, method=method, rows=rows)
            data["runs"].append(current)
            try:
                tick = perf_counter_ns()
                for uid in ids:
                    rows.append(one(method, examples[uid]))
                before_queue = perf_counter_ns()
                current["queue"] = desk_scores.queue({r.uid: r for r in rows})
                end = perf_counter_ns()
                current.update(ns=end-tick, queue_ns=end-before_queue)
                if guard(server) != data["ollama"]:
                    raise RuntimeError("Server version changed")
            except Exception as exc:
                current["failure"] = type(exc).__name__
                save()
                raise
            save()
            print(rnd+1, method, round(current["ns"]/1e9, 3), "s", sum(r.calls for r in rows),
                  "JEV calls", sum(bool(r.line) for r in rows), "reads", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--ollama", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with args.out.open("x", encoding="utf8", newline="\n") as stream:
        run(args.archive, args.ollama, stream)
