"""Collect all test alternatives, for assessment only. Logged rows contain no article text."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from jjm.compile import RENDERING_DIGEST
from jjm.profiles import load_profiles
from trials.desk_data import content
from trials.evidence_run import predict
from trials.news_timing import ROOT
from trials.paired import DIGEST, TAG
from trials.verify_data import CRITERION, LIMIT, MANIFEST, OPTIONS, fingerprint, passages, split
from trials.wiki_data import PLAN
from trials.wiki_timing import guard, request

HERE = Path(__file__).parent
GRID = HERE / "verify-grid.json"
FROZEN = "8fc768d1cfa3c2a47811e388967c8bdd6292f9805c48fded38615c181f6f4923"
BUDGET = 20


def template():
    q = json.loads((ROOT / "examples/routing/request.json").read_bytes())
    q.update(criteria=[CRITERION], scope_id="trial.verify", timeout_ms=PLAN["timeout_ms"])
    return q


@contextmanager
def connection(host):
    with TemporaryDirectory() as tmp:
        p = Path(tmp) / "profiles.json"
        p.write_text(json.dumps(dict(profiles=[dict(id="jev", adapter="autotrust-jev",
                           model=TAG, digest=DIGEST, endpoint=host)])))
        profiles = load_profiles(str(p))
        yield profiles, profiles["jev"].adapter()


def order(group, slot, ids):
    return sorted(ids, key=lambda i: fingerprint(["verify", group, slot, i]))


def schedule(manifest):
    for group in ("calibration", "test"):
        lines = {r[0]: [0] + [line for line, _ in r[4]] for r in manifest[group]}
        for slot in range(LIMIT + 1):
            yield group, slot, [(i, lines[i][slot]) for i in order(group, slot, lines) if slot < len(lines[i])]


def call(profiles, profile, q, article, line=0, passage=""):
    tick = perf_counter_ns()
    uid, day, title = article
    text = content(title, passage)
    pred = predict(profiles, profile, request(q, (uid, day, text, None)))
    weights = [pred["weights"][key] for key in OPTIONS]
    if list(OPTIONS)[weights.index(max(weights))] != pred["selected"]:
        raise ValueError("Choice or label order changed")
    return [uid, line, weights, perf_counter_ns()-tick]


def check(server, version):
    if guard(server) != version:
        raise RuntimeError("Server version changed")


def verify_inputs(manifest):
    if fingerprint(manifest) != FROZEN or manifest != json.loads(MANIFEST.read_bytes()):
        raise ValueError("Manifest differs from the frozen decision problem")


def run(archive, host, out):
    manifest, train, calibration, test, raw = split(archive)
    verify_inputs(manifest)
    # No source tags or references enter the inference loop.
    titles = {r[0]: r[:3] for r in calibration + test}
    candidates = {i: dict(passages(raw[i-1]["text"])) for i in titles}
    q = template()
    data = dict(manifest=FROZEN, model=DIGEST, rendering=RENDERING_DIGEST, python=platform.python_version(),
                system=platform.system(), runs=[])

    def save():
        out.seek(0)
        json.dump(data, out, separators=(",", ":"), allow_nan=False)
        out.write("\n")
        out.truncate()
        out.flush()

    with connection(host) as (profiles, server):
        data["version"] = guard(server)
        try:
            warm = next(r[:3] for r in train if passages(raw[r[0]-1]["text"]))
            line, text = passages(raw[warm[0]-1]["text"])[0]
            tick = perf_counter_ns()
            call(profiles, "jev", q, warm)
            call(profiles, "jev", q, warm, line, text)
            data["warm_ns"] = perf_counter_ns() - tick
            print("Warm-up complete", flush=True)
            save()
            for group, slot, pairs in schedule(manifest):
                check(server, data["version"])
                current = dict(group=group, slot=slot, rows=[])
                data["runs"].append(current)
                for i, line in pairs:
                    text = candidates[i][line] if line else ""
                    current["rows"].append(call(profiles, "jev", q, titles[i], line, text))
                check(server, data["version"])
                current["ns"] = sum(row[-1] for row in current["rows"])
                print(group, slot, len(pairs), round(current["ns"]/1e9, 2), "s", flush=True)
                save()
        except Exception as exc:
            data["failure"] = type(exc).__name__
            save()
            raise


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--ollama", required=True)
    cli.add_argument("--out", type=Path, required=True)
    a = cli.parse_args()
    with a.out.open("x", encoding="utf8", newline="\n") as out:
        run(a.archive, a.ollama, out)
