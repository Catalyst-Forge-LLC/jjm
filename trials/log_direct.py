"""Call Ollama System One directly on the frozen claims with and without JJM's state header."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from jjm.adapters.base import check_weights
from jjm.compile import render_state
from jjm.contract import ASSERTION_OUTCOMES
from trials.log_trial import requests
from trials.paired import DIGEST, TAG, jev, local_api


def fingerprint(cases):
    return hashlib.sha256(json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def scores(result):
    weights = result["weights"]
    if (set(weights) != set(ASSERTION_OUTCOMES) or any(type(p) not in (float, int) for p in weights.values())
            or result["selected"] != max(ASSERTION_OUTCOMES, key=weights.get)):
        raise ValueError("Unexpected JEV readout")
    first, second, _ = sorted(check_weights(list(weights.values()), len(ASSERTION_OUTCOMES)), reverse=True)
    return first - second, first


def validate(data, items):
    if (data["model"], data["digest"], data["cases"]) != (TAG, DIGEST, fingerprint(items)):
        raise ValueError("Model or cases changed")
    if [r["id"] for r in data["rows"]] != [c["id"] for c in items]:
        raise ValueError("Mismatched case order")


def measure(call, guard=None):
    pairs = list(requests())
    rows = []

    def checked(path, body):
        if body is not None and guard:
            guard()
        response = call(path, body)
        if body is not None and response.get("model") != TAG:
            raise ValueError("Unexpected model in System One response")
        return response

    for case, req in pairs:
        row = {"id": case["id"]}
        for key, record in (("raw", case["record"]), ("matched", render_state(req["state"]))):
            # The standalone runner checks the pin before sending a record.
            predict, _ = jev(checked)
            choice, weights = predict(record, case["claim"])
            row[key] = {"selected": choice, "weights": weights}
            scores(row[key])
        rows.append(row)
    return {"model": TAG, "digest": DIGEST, "cases": fingerprint([c for c, _ in pairs]), "rows": rows}


def save(data, path):
    with Path(path).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(data, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ollama", required=True, help="local Ollama IP URL with port")
    parser.add_argument("--out", required=True, help="new JSON file")
    args = parser.parse_args()
    save(measure(local_api(args.ollama)), args.out)
