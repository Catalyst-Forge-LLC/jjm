"""Timed replay of the frozen News Aggregator design in news-protocol.md."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from zipfile import ZipFile

from jjm.adapters.base import check_weights
from jjm.compile import compile_criterion, render_state
from jjm.contract import load_request
from jjm.engine import evaluate
from jjm.profiles import load_profiles
from jjm.routing import route
from trials.paired import DIGEST, TAG, jev, local_api

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "1f5f08691f0ce576cb0b5cfdbcb8c55e0ec14dda8f3e07933da72c500338845a"
CUT = int(datetime(2014, 7, 1, tzinfo=timezone.utc).timestamp() * 1000)
LABELS = dict(b="business", t="technology", e="entertainment", m="health")
OPTIONS = dict(business="Business", technology="Science and technology",
               entertainment="Entertainment", health="Health")
QUESTION = "Which section should publish this headline?"
CRITERION = dict(id="section", version="1", kind="choice", question=QUESTION,
                 options=[dict(id=k, description=v) for k, v in OPTIONS.items()],
                 required_evidence_ids=[], accept_outcomes=[])
ORDER = ("SDR", "DRS", "RSD")
SIZE = 240
BELOW = 0.70


def split(rows, size=SIZE):
    sides, seen, candidates = {}, set(), []
    for rid, title, label, story, stamp in rows:
        side = 1 if stamp < CUT else 2
        sides[story] = sides.get(story, 0) | side
        key = " ".join(title.casefold().split())
        if key and key not in seen:
            candidates.append((rid, title, label, story))
            seen.add(key)
    train, later, count = [], [], Counter()
    for row in candidates:
        story = row[3]
        if sides[story] == 1 and count[story] < 4:
            train.append(row)
        elif sides[story] == 2 and not count[story]:
            later.append(row)
        count[story] += 1
    later.sort(key=lambda r: hashlib.sha256(r[3].encode()).digest())
    if (size is not None and len(later) < size) or not train:
        raise ValueError("Incomplete split")
    return train, later[:size], len(later), sum(v == 3 for v in sides.values())


def records(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCE:
        raise ValueError("Wrong UCI archive")
    with ZipFile(path) as z, z.open("newsCorpora.csv") as data:
        for line in data:
            rid, title, _, _, label, story, _, stamp = line.decode("utf8").rstrip("\r\n").split("\t")
            yield int(rid), title, LABELS[label], story, int(stamp)


def dataset(path):
    return split(records(path))


def direct(api, body):
    question = dict(type="choice", instructions=QUESTION, criteria=OPTIONS)
    response = api("/v1/systemone", dict(model=TAG, state=body, questions={"verdict": question}))
    item = response["answers"]["verdict"]
    weights = item["probabilities"]
    if (response["model"] != TAG or item["type"] != "choice" or set(weights) != set(OPTIONS)
            or any(type(v) not in (float, int) for v in weights.values())
            or item["choice"] != max(OPTIONS, key=weights.get)):
        raise ValueError("Invalid direct prediction")
    check_weights([weights[k] for k in OPTIONS], len(OPTIONS))
    return item["choice"], 1


def decide(mode, req, profiles, api):
    if mode == "D":
        return direct(api, req["state"]["content"])
    if mode == "S":
        item = evaluate(req, profiles)["results"][0]
        if item["acceptance"]["status"] != "pass":
            raise RuntimeError(item["acceptance"]["reason_codes"])
        return item["prediction"]["selected"], 0
    if mode != "R":
        raise ValueError(mode)
    result = route(req, profiles, to="jev", below=BELOW)
    if result["status"] != "pass" or result["secondary_calls"] != int(result["primary_score"] < BELOW):
        raise RuntimeError(result["reason_codes"])
    return result["selected"], result["secondary_calls"]


def run(archive, host, guard=None):
    import sklearn
    api = local_api(host)
    train, test, pool, crossing = dataset(archive)
    print("examples", len(train), "later stories", pool, "test", len(test), flush=True)
    config = json.loads((ROOT / "examples/routing/profiles.json").read_bytes())
    small, large = config["profiles"]
    small["artifacts"] = "heads"
    large.update(endpoint=host, model=TAG, digest=DIGEST)
    template = json.loads((ROOT / "examples/routing/request.json").read_bytes())
    template.update(criteria=[CRITERION], scope_id="trial.news", timeout_ms=180000)

    def prepare(row):
        state = dict(template["state"], content=row[1])
        return load_request(json.dumps(dict(template, request_id=f"story-{row[0]}", state=state)).encode())

    requests = [prepare(r) for r in test]
    results = dict(archive=SOURCE, model=DIGEST, threshold=BELOW, question=QUESTION,
                   python=platform.python_version(), sklearn=sklearn.__version__, earlier=len(train),
                   training_stories=len({r[3] for r in train}), later_stories=pool, crossing=crossing,
                   rows=[[r[0], r[2]] for r in test], runs=[])
    with TemporaryDirectory() as tmp:
        profile = Path(tmp) / "profiles.json"
        profile.write_text(json.dumps(config), encoding="utf8")
        profiles = load_profiles(str(profile))
        adapter = profiles["cpu"].adapter()
        t0 = perf_counter_ns()
        texts = [render_state({"content": r[1], "evidence": []}) for r in train]
        fit = adapter.fit(compile_criterion(CRITERION), texts, [r[2] for r in train],
                          label_source={"kind": "provider"}, promote=True)
        results.update(fit_ns=perf_counter_ns()-t0, fitted=fit.artifact["training"]["fit_count"])
        print("fit seconds", results["fit_ns"]/1e9, flush=True)
        if guard:
            guard()
        jev(api)
        warm = prepare(train[0])
        for mode in ORDER[0]:
            decide(mode, warm, profiles, api)
        # Keep the timed loop free of console I/O, label comparisons and health probes.
        for order in ORDER:
            for mode in order:
                if guard:
                    guard()
                jev(api)
                t0 = perf_counter_ns()
                decisions = [decide(mode, req, profiles, api) for req in requests]
                elapsed = perf_counter_ns()-t0
                jev(api)
                print(mode, round(elapsed/1e9, 3), "s", sum(c for _, c in decisions), "calls", flush=True)
                results["runs"].append(dict(method=mode, ns=elapsed, decisions=decisions))
    return results


def save(archive, host, out, guard=None):
    if out.exists():
        raise FileExistsError(out)
    data = run(archive, host, guard)
    with out.open("x", encoding="utf8", newline="\n") as f:
        json.dump(data, f, allow_nan=False, separators=(",", ":"))
        f.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--ollama", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    save(args.archive, args.ollama, args.out)
