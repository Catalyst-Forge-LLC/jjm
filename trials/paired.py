"""Frozen 90-case paired trial. See docs/PAIRED.md for the protocol."""
from __future__ import annotations

import argparse
import csv
import hashlib
import ipaddress
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path

from jjm.compile import PLAIN_ASSERTION
from jjm.contract import ASSERTION_OUTCOMES, load_request
from jjm.engine import evaluate
from jjm.profiles import load_profiles

HERE = Path(__file__).parent
TAG = "autotrust-jev:latest"
DIGEST = "ae39b218bea7ed8fe0b3b2500ae62ef682c06248c387343c129afeb4dbf4d38a"
METHODS = ("plain", "jev", "local")
WARMUP = ("A striped test card is on the table.", "The test card is striped.")


def dataset():
    cases = [json.loads(line) for line in (HERE / "paired-cases.jsonl").read_text(encoding="utf8").splitlines()]
    if len(cases) != 90 or len(set(r["record"] for r in cases)) != 90:
        raise ValueError("Expected 90 unique fictional records")
    payload = json.dumps(cases, sort_keys=True, separators=(",", ":")).encode()
    return cases, hashlib.sha256(payload).hexdigest()


def jjm(profile_id):
    profiles = load_profiles(str(HERE / "assertion-profile.json"))
    profile = profiles[profile_id]
    if profile.config["allow_download"]:
        raise ValueError("Offline models only")
    template = json.loads((HERE.parent / "examples/export-completed.json").read_text())
    template.update(scope_id="trial.paired", profile_id=profile_id, timeout_ms=180000)
    criterion = template["criteria"][0]
    criterion.update(id="verdict", required_evidence_ids=[], accept_outcomes=[])

    def predict(record, claim):
        template["state"]["content"] = record
        criterion["question"] = claim
        result = evaluate(load_request(json.dumps(template).encode()), profiles)["results"][0]
        if result["acceptance"]["status"] != "pass":
            raise RuntimeError(result["acceptance"])
        pred = result["prediction"]
        return pred["selected"], pred["weights"]

    return predict, profile.adapter().model_identity()["revision"]


def jev(call):
    info, = [m for m in call("/api/tags", None)["models"] if m["name"] == TAG]
    if info["digest"] != DIGEST:
        raise ValueError("AutoTrust checkpoint changed")

    def predict(record, claim):
        question = dict(type="choice", instructions=PLAIN_ASSERTION["prefix"] + claim,
                        criteria={key: PLAIN_ASSERTION[key] for key in ASSERTION_OUTCOMES})
        result = call("/v1/systemone", dict(model=TAG, state=record, questions={"verdict": question}))
        answer = result["answers"]["verdict"]
        return answer["choice"], answer["probabilities"]

    return predict, info["digest"]


def run(method, output, call=None, guard=None):
    cases, fingerprint = dataset()
    if guard:
        guard()
    predict, revision = jev(call) if method == "jev" else jjm(method)
    predict(*WARMUP)
    with Path(output).open("x", encoding="utf8", newline="\n") as out:
        for i, case in enumerate(cases, 1):
            if guard:
                guard()
            start = time.perf_counter()
            choice, weights = predict(case["record"], case["claim"])
            ms = round((time.perf_counter() - start) * 1000, 2)
            if (set(weights) != set(ASSERTION_OUTCOMES) or choice not in weights
                    or any(not 0 <= v <= 1 for v in weights.values())
                    or not math.isclose(sum(weights.values()), 1, abs_tol=1e-5)
                    or weights[choice] != max(weights.values())):
                raise ValueError(f"Invalid weights on case {i}")
            item = dict(i=i, method=method, cases=fingerprint, revision=revision, choice=choice,
                        weights=weights, elapsed_ms=ms)
            print(json.dumps(item, allow_nan=False), file=out, flush=True)
            if i % 15 == 0:
                print(method, i, flush=True)


def merge(directory, output):
    cases, fingerprint = dataset()
    results = []
    for method in METHODS:
        raw = Path(directory, f"{method}.jsonl").read_text(encoding="utf8")
        rows = [json.loads(line) for line in raw.splitlines()]
        if len(rows) != len(cases) or any(
                r["i"] != i or r["method"] != method or r["cases"] != fingerprint
                for i, r in enumerate(rows, 1)):
            raise ValueError("Trial is incomplete, reordered or mismatched")
        results.append(rows)
    with Path(output).open("x", encoding="utf-8", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["message", "label", "topic"] + [c for m in METHODS for c in (m, m+"_gap")])
        for case, *answers in zip(cases, *results, strict=True):
            row = [case["record"] + "  |  Claim — " + case["claim"], case["label"], case["topic"]]
            for a in answers:
                first, second, _ = sorted(a["weights"].values(), reverse=True)
                row.extend([a["choice"], first-second])
            writer.writerow(row)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect")


def local_api(url):
    parsed = urllib.parse.urlsplit(url)
    address = ipaddress.ip_address(parsed.hostname)
    if (parsed.scheme != "http" or parsed.path or parsed.query or parsed.fragment or parsed.username
            or not (address.is_loopback or address.is_private or
                    address in ipaddress.ip_network("100.64.0.0/10"))):
        raise ValueError("Use a local IP and port for the Ollama server.")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def call(path, body):
        raw = json.dumps(body).encode() if body else None
        req = urllib.request.Request(url + path, data=raw, headers={"Content-Type": "application/json"})
        with opener.open(req, timeout=180) as response:
            return json.load(response)
    return call


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=(*METHODS, "merge"))
    parser.add_argument("output")
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--ollama", help="explicit private IP URL, only used for jev")
    args = parser.parse_args()
    if args.method == "merge":
        if not args.inputs:
            parser.error("--inputs required for merge")
        merge(args.inputs, args.output)
    elif args.method == "jev":
        if not args.ollama:
            parser.error("--ollama required for jev")
        run("jev", args.output, local_api(args.ollama))
    else:
        run(args.method, args.output)
