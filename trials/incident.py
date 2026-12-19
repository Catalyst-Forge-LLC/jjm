"""Replay the incident handoff protocol or measure both arms on one pinned local JEV."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from jjm.contract import load_request
from jjm.engine import evaluate
from jjm.facts import VERSION, verify_facts
from jjm.profiles import load_profiles
from trials.log_direct import fingerprint, save, scores, validate
from trials.paired import DIGEST, TAG, jev, local_api

HERE = Path(__file__).parent
SAVED = HERE / "incident-results.json"


def cases():
    return [json.loads(line) for line in (HERE / "incident-cases.jsonl").read_text(encoding="utf8").splitlines()]


def measure(host, guard=None):
    call = local_api(host)
    template = json.loads((HERE.parent / "examples/jev/request.json").read_bytes())
    template.update(criteria=template["criteria"][:1], scope_id="trial.incidents", timeout_ms=180000)
    criterion = template["criteria"][0]
    criterion.update(id="verdict", accept_outcomes=[])
    entry = dict(id="jev", adapter="autotrust-jev", model=TAG, digest=DIGEST, endpoint=host)
    with TemporaryDirectory() as tmp:
        profile = Path(tmp) / "profile.json"
        profile.write_text(json.dumps({"profiles": [entry]}), encoding="utf8")
        profiles = load_profiles(str(profile))
    items = cases()
    rows = []
    for case in items:
        template["state"].update(id=case["id"], content=case["record"])
        template["request_id"] = case["id"]
        criterion["question"] = case["claim"]
        request = load_request(json.dumps(template).encode())
        if guard:
            guard()
        predict, _ = jev(call)
        choice, weights = predict(case["record"], case["claim"])
        if guard:
            guard()
        checked = case["topic"] != "note"
        result = evaluate(request, profiles, verify_facts=checked)["results"][0]
        if result["status"] != "evaluated":
            raise RuntimeError((case["id"], result["acceptance"]))
        proof = result["provenance"]["diagnostics"].get("fact_check", {})
        prediction = result["prediction"]
        if checked and not proof.get("selected"):
            raise ValueError("Expected the existing log check to cover structured telemetry")
        rows.append(dict(id=case["id"], raw=dict(selected=choice, weights=weights),
                         jjm={k: prediction[k] for k in ("selected", "weights")},
                         check=proof.get("selected"), gate=result["acceptance"]["status"]))
    return dict(model=TAG, digest=DIGEST, cases=fingerprint(items), verifier=VERSION, rows=rows)


def summarize(data):
    items = cases()
    validate(data, items)
    if data["verifier"] != VERSION:
        raise ValueError("Verifier changed")
    rows = data["rows"]
    for case, row in zip(items, rows, strict=True):
        check = None
        if case["topic"] != "note":
            proof = verify_facts({"content": case["record"], "evidence": []}, case["claim"])
            check = proof["selected"]
            if check is None:
                raise ValueError("Unsupported structured record")
        gate = "hold" if check and row["jjm"]["selected"] != check else "pass"
        if (check, gate) != (row["check"], row["gate"]):
            raise ValueError("Saved decision does not replay")

    def queue(key, metric=0, rules=False, budget=None):
        # Rank without labels. For rules alone, use only the actual disagreements.
        def disagrees(row):
            return row["check"] is not None and row[key]["selected"] != row["check"]

        ranked = sorted(rows, key=lambda r: (rules and not disagrees(r), scores(r[key])[metric], r["id"]))
        if budget is None:
            budget = sum(map(disagrees, rows))
        held = [r["id"] for r in ranked[:budget]]
        wrong = [r["id"] for r, case in zip(rows, items) if r[key]["selected"] != case["label"]]
        return dict(held=held, wrong=wrong, escaped=[i for i in wrong if i not in held])

    live = queue("jjm", rules=True)
    limit = len(live["held"])
    return dict(jjm=live, direct=queue("raw", budget=limit), top=queue("raw", metric=1, budget=limit),
                matched=queue("jjm", budget=limit), directRules=queue("raw", rules=True),
                sixDirect=queue("raw", budget=6), sixJJM=queue("jjm", rules=True, budget=6))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ollama", help="local Ollama IP URL with port for a fresh run")
    parser.add_argument("--out", help="new JSON file for live results")
    args = parser.parse_args()
    if bool(args.ollama) != bool(args.out):
        parser.error("Supply both --ollama and --out to score again, or neither to replay.")
    results = measure(args.ollama) if args.ollama else json.loads(SAVED.read_bytes())
    report = summarize(results)
    if args.out:
        save(results, args.out)
    for name, row in report.items():
        print(name, "errors", len(row["wrong"]), "reviews", len(row["held"]), "errors outside", len(row["escaped"]))
