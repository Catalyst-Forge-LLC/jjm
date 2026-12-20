"""Confirm the predeclared 0.70 routing policy with fresh calls, independent of the score replay."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from jjm import errors
from jjm.contract import load_request
from jjm.engine import evaluate
from trials.paired import DIGEST
from trials.status_data import CRITERION, MANIFEST, dataset
from trials.status_external import EXTRA_MANIFEST, external
from trials.status_run import ROOT, prepared


def route(request, profiles, guard=None):
    # No other hold or rejection permits the application to forward the text.
    cpu_request = {**request, "profile_id": "cpu",
                   "requirements": {**request["requirements"], "min_top_mass": 0.70}}
    cpu = evaluate(cpu_request, profiles)["results"][0]
    selected = cpu
    calls = 0
    if (cpu["status"] == "evaluated" and cpu["acceptance"]["status"] == "hold"
            and cpu["acceptance"]["reason_codes"] == [errors.TOP_MASS_BELOW_MINIMUM]):
        if guard:
            guard()
        selected = evaluate(request, profiles)["results"][0]
        calls = selected["provenance"]["runtime"]["adapter_calls"]
        if calls != 1:
            raise RuntimeError("Expected one successful JEV inference")
    if selected["acceptance"]["status"] != "pass":
        raise RuntimeError(selected["acceptance"]["reason_codes"])
    return dict(selected=selected["prediction"]["selected"], calls=calls)


def measure(directory, host, stress=False, guard=None):
    train, test, manifest = (external if stress else dataset)(directory)
    if manifest != json.loads((EXTRA_MANIFEST if stress else MANIFEST).read_bytes()):
        raise ValueError("Frozen snapshot changed")
    template = json.loads((ROOT / "examples/jev/request.json").read_bytes())
    template.update(criteria=[CRITERION], scope_id="trial.status", timeout_ms=180000)
    rows = []
    with TemporaryDirectory() as tmp:
        profiles = prepared(host, tmp, train)
        for i, row in enumerate(test, 1):
            template["state"].update(id=f"update-{i}", content=row["body"])
            template["request_id"] = f"update-{i}"
            decision = route(load_request(json.dumps(template).encode()), profiles, guard)
            rows.append(decision)
    return dict(digest=DIGEST, cases=manifest["test"]["digest"], threshold=0.70, rows=rows)


def save_run(path, *args, **kwargs):
    if path.exists():
        raise FileExistsError(path)
    data = measure(*args, **kwargs)
    with path.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(json.dumps(data, separators=(",", ":"))+"\n")
    print(len(data["rows"]), "updates", sum(r["calls"] for r in data["rows"]), "JEV calls", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feeds", required=True, type=Path)
    parser.add_argument("--ollama", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--stress", action="store_true")
    args = parser.parse_args()
    save_run(args.out, args.feeds, args.ollama, args.stress)
