"""Score the frozen log challenge through JJM. The judges never receive labels or each other's outputs."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from jjm.contract import load_request
from jjm.engine import evaluate
from jjm.profiles import load_profiles

ROOT = Path(__file__).resolve().parents[1]


def run(profiles, output):
    req = json.loads((ROOT / "examples/jev/request.json").read_bytes())
    req.update(criteria=req["criteria"][:1], scope_id="trial.logs", timeout_ms=180000)
    criterion = req["criteria"][0]
    criterion.update(id="verdict", accept_outcomes=[])
    stats = Counter()
    rows = []
    cases = [json.loads(line) for line in (ROOT / "trials/log-cases.jsonl").read_text().splitlines()]
    if len(cases) != 24 or len({row["id"] for row in cases}) != len(cases):
        raise ValueError("Expected 24 unique log cases")
    for case in cases:
        req["state"].update(content=case["record"], id=case["id"])
        req["request_id"] = case["id"]
        criterion["question"] = case["claim"]
        request = load_request(json.dumps(req).encode())
        result = evaluate(request, profiles, check_with="plain", verify_facts=True)["results"][0]
        detail = result["provenance"]["diagnostics"]
        second = detail.get("second_opinion", {})
        proof = detail.get("fact_check", {})
        if result["status"] != "evaluated" or second.get("gate") != "pass" or not proof.get("selected"):
            raise RuntimeError((case["id"], result["acceptance"], second.get("reasons")))
        primary = result["prediction"]
        gate = result["acceptance"]["status"]
        a, b, expected = primary["selected"], second["selected"], case["label"]
        stats["jev_correct"] += a == expected
        stats["plain_correct"] += b == expected
        stats["split"] += a != b
        stats["shared_error"] += a == b != expected
        stats["rule_miss"] += proof["selected"] != expected
        stats[gate] += 1
        stats["wrong_pass"] += gate == "pass" and a != expected
        stats["held_correct_primary"] += gate == "hold" and a == expected
        review = "Model split" if a != b else "Agreement challenged" if gate == "hold" else "Passed"
        message = (f'{case["id"]} / {case["record"]} Claim: {case["claim"]} '
                   f'Check basis: {proof["basis"].replace("_", " ")}.')
        rows.append(dict(message=message, label=expected, topic=case["topic"], verifier=proof["selected"],
                         review=review, jev=a,
                         jev_gap=primary["margin"], plain=b, plain_gap=second["margin"]))
    with Path(output).open("x", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(stats, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profiles", required=True, help="operator profiles containing jev and plain")
    parser.add_argument("--out", required=True, help="new CSV file")
    args = parser.parse_args()
    run(load_profiles(args.profiles), args.out)
