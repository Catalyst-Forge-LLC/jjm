"""Time small-model features using the frozen early training pool. No JEV response is loaded."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from jjm.compile import RENDERING_DIGEST, compile_criterion, render_state
from jjm.profiles import load_profiles
from trials.verify_data import CRITERION, passages, split
from trials.verify_grid import FROZEN, HERE, call, template, verify_inputs
from trials.wiki_data import PLAN

LOCAL = HERE / "verify-local.json"


def inputs(train, raw, use_lead):
    def text(uid, title):
        candidates = passages(raw[uid-1]["text"]) if use_lead else []
        return render_state({"content": candidates[0][1] if candidates else title, "evidence": []})

    records = [(text(uid, title), label) for uid, _, title, label in train]
    counts = Counter(x for x, _ in records)
    return [(x, label) for x, label in records if counts[x] == 1]


@contextmanager
def fitted(train, raw):
    with TemporaryDirectory() as folder:
        profile = Path(folder) / "local.json"
        profile.write_text(json.dumps(dict(profiles=[
            dict(PLAN["small"], id=k, artifacts=k) for k in ("title", "passage")])))
        q = template()
        profiles = load_profiles(str(profile))
        compiled = compile_criterion(CRITERION)
        fits = {}
        for key in ("title", "passage"):
            tick = perf_counter_ns()
            available = inputs(train, raw, key == "passage")
            texts, labels = zip(*available, strict=True)
            fit = profiles[key].adapter().fit(compiled, list(texts), list(labels),
                                        label_source={"kind": "provider"}, promote=True)
            fits[key] = dict(ns=perf_counter_ns()-tick, available=len(texts),
                             fitted=fit.artifact["training"]["fit_count"])
        warm = next(r[:3] for r in train if passages(raw[r[0]-1]["text"]))
        tick = perf_counter_ns()
        local_rows(profiles, q, warm, raw[warm[0]-1]["text"])
        yield profiles, q, fits, perf_counter_ns()-tick


def local_rows(profiles, q, article, body):
    uid, day, _ = article
    title = call(profiles, "title", q, article)
    tick = perf_counter_ns()
    candidates = passages(body)
    elapsed = perf_counter_ns()-tick
    rows = [title]
    for line, text in candidates:
        # Rank from the passage alone. The JEV requests use title plus candidate.
        row = call(profiles, "passage", q, (uid, day, text), line)
        rows.append(row)
    return [uid, elapsed, rows]


def run(archive):
    import sklearn

    manifest, train, calibration, test, raw = split(archive)
    verify_inputs(manifest)
    with fitted(train, raw) as (profiles, q, fits, warm):
        data = dict(manifest=FROZEN, rendering=RENDERING_DIGEST, python=platform.python_version(),
                    sklearn=sklearn.__version__, fits=fits, warm_ns=warm)
        print("fits", fits, flush=True)
        for group, articles in (("calibration", calibration), ("test", test)):
            data[group] = [local_rows(profiles, q, r[:3], raw[r[0]-1]["text"]) for r in articles]
            print(group, sum(len(rows) for _, _, rows in data[group]), "predictions", flush=True)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with args.out.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(run(args.archive), stream, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
