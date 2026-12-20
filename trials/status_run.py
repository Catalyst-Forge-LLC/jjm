"""Run the frozen public status experiment. The temporary fitted model never enters a live profile."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from jjm.adapters.base import check_weights
from jjm.compile import compile_criterion, render_state
from jjm.contract import load_request
from jjm.engine import evaluate
from jjm.profiles import load_profiles
from trials.paired import DIGEST, TAG, jev, local_api
from trials.status_external import EXTRA_MANIFEST, external
from trials.status_data import CRITERION, MANIFEST, OPTIONS, QUESTION, dataset

ROOT = Path(__file__).resolve().parents[1]


def direct(call, body):
    jev(call)  # Check the exact model tag and digest before every direct query.
    question = dict(type="choice", instructions=QUESTION, criteria=OPTIONS)
    result = call("/v1/systemone", dict(model=TAG, state=body, questions={"verdict": question}))
    item = result["answers"]["verdict"]
    p = item["probabilities"]
    if (result["model"] != TAG or set(p) != set(OPTIONS) or item["choice"] != max(OPTIONS, key=p.get)
            or any(type(w) not in (float, int) for w in p.values())):
        raise ValueError("Invalid direct response")
    return check_weights([p[k] for k in OPTIONS], len(OPTIONS))


def prepared(host, tmp, train):
    cpu = json.loads((ROOT / "examples/tfidf/profile.json").read_bytes())["profiles"][0]
    cpu.update(id="cpu", artifacts="heads")
    entry = dict(id="jev", adapter="autotrust-jev", model=TAG, digest=DIGEST, endpoint=host)
    profile = Path(tmp) / "profile.json"
    profile.write_text(json.dumps({"profiles": [entry, cpu]}), encoding="utf8")
    profiles = load_profiles(str(profile))
    texts = [render_state({"content": r["body"], "evidence": []}) for r in train]
    profiles["cpu"].adapter().fit(compile_criterion(CRITERION), texts, [r["label"] for r in train],
                                  label_source={"kind": "human"}, promote=True)
    return profiles


def run(directory, host, out, guard=None, stress=False):
    call = local_api(host)
    train, test, manifest = external(directory) if stress else dataset(directory)
    expected = EXTRA_MANIFEST if stress else MANIFEST
    if manifest != json.loads(expected.read_bytes()):
        raise ValueError("Frozen snapshot changed")
    template = json.loads((ROOT / "examples/jev/request.json").read_bytes())
    template.update(criteria=[CRITERION], scope_id="trial.status", timeout_ms=180000)
    start = 0
    if out.exists():
        saved = [json.loads(l) for l in out.read_bytes().splitlines()]
        if [r["update"] for r in saved] != [r["update"] for r in test[:len(saved)]]:
            raise ValueError("Not a prefix of this test split")
        start = len(saved)
    with TemporaryDirectory() as tmp, out.open("a", encoding="utf8", newline="\n") as stream:
        profiles = prepared(host, tmp, train)
        for i, row in enumerate(test[start:], start + 1):
            template["state"].update(id=f"update-{i}", content=row["body"])
            template["request_id"] = f"update-{i}"
            request = load_request(json.dumps(template).encode())
            if guard:
                guard()
            raw = direct(call, row["body"])
            if guard:
                guard()
            result = evaluate(request, profiles, check_with="cpu")["results"][0]
            if result["status"] != "evaluated":
                raise RuntimeError((i, result["acceptance"]))
            peer = result["provenance"]["diagnostics"]["second_opinion"]
            if peer["gate"] != "pass":
                raise RuntimeError((i, peer["reasons"]))
            current = result["prediction"]
            record = {k: row[k] for k in ("provider", "incident", "update", "label")}
            record.update(raw=raw, jjm=[current["weights"][k] for k in OPTIONS],
                          cpu=[peer["weights"][k] for k in OPTIONS], gate=result["acceptance"]["status"])
            if (record["gate"] != ("pass" if current["selected"] == peer["selected"] else "hold")):
                raise ValueError("Unexpected decision")
            stream.write(json.dumps(record, allow_nan=False, separators=(",", ":")) + "\n")
            stream.flush()
            if i == 1 or i % 25 == 0 or i == len(test):
                print(i, "of", len(test), "paired", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stress", action="store_true", help="run the separate six-provider cohort")
    parser.add_argument("--feeds", required=True, type=Path)
    parser.add_argument("--ollama", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    run(args.feeds, args.ollama, args.out, stress=args.stress)
