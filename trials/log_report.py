"""Build the standalone JJM study from saved study results, without inference."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from jjm.cli import build_parser
from jjm.compile import PLAIN_ASSERTION, STATE_HEADER, render_state
from jjm.report import analyze, render
from trials import incident, status_scores
from trials.log_direct import scores, validate
from trials.log_trial import ROOT, requests

HERE = Path(__file__).parent


def controls(data, saved):
    pairs = list(requests())
    validate(saved, [c for c, _ in pairs])
    evidence = []
    correct = 0
    changed = []
    for (case, req), row, source, prediction, check in zip(
            pairs, saved["rows"], data["rows"], data["models"][0]["results"], data["checks"], strict=True):
        prefix = f'{case["id"]} / {case["record"]} Claim: {case["claim"]} '
        if (not source[3].startswith(prefix) or source[1:3] != [case["label"], case["topic"]]
                or render_state(req["state"]) != STATE_HEADER + "\n" + case["record"]):
            raise ValueError("The saved comparison does not match the input pair")
        scores(row["raw"])
        matched = row["matched"]
        if (matched["selected"], scores(matched)[0]) != tuple(prediction):
            raise ValueError("The identical-input control failed to reproduce the JJM result")
        correct += row["raw"]["selected"] == case["label"]
        if row["raw"]["selected"] != matched["selected"]:
            changed.append(case["id"])
        evidence.append({**case, **row, "check": check})
    return {**saved, "rows": evidence, "correct": correct, "changed": changed,
            "header": STATE_HEADER, "instructions": PLAIN_ASSERTION}


def report_data():
    args = build_parser().parse_args([
        "report", str(ROOT / "examples/log-comparison.csv"),
        "--model", "AutoTrust JEV", "jev", "jev_gap", "--model", "Qwen3-4B", "default", "default_gap",
        "--jjm-baseline", "default", "--check-answer", "verifier",
        "--check-context", "Both JJM setups judged the same 24 synthetic claims about times and counts. "
        "These scores come before review. JJM’s local rules flagged all five errors in the upgrade.",
        "--slice", "topic", "--title", "JJM backend upgrade", "--include-text",
    ])
    data = analyze(args)
    direct = controls(data, json.loads((HERE / "log-jev-control.json").read_bytes()))
    saved = json.loads(incident.SAVED.read_bytes())
    queues = incident.summarize(saved)
    rows = [{**c, **r} for c, r in zip(incident.cases(), saved["rows"], strict=True)]
    # The walkthrough explains these specific frozen observations. Never reuse its copy for a new run.
    if (direct["correct"] != 21 or direct["changed"] != ["log-11", "log-19"]
            or [m["errors"] for m in data["models"]] != [5, 9]
            or len(rows) != 36 or data["checks"] != [r[1] for r in data["rows"]]
            or any(r["raw"]["selected"] != r["jjm"]["selected"] for r in rows)
            or set(queues["jjm"]["held"]) != set(queues["direct"]["wrong"])
            or len(queues["jjm"]["held"]) != 7 or len(queues["direct"]["escaped"]) != 4):
        raise ValueError("Frozen study changed. Revisit the walkthrough before rebuilding.")
    data["control"] = direct
    data["incident"] = {**saved, "rows": rows, "queues": queues}
    public = status_scores.read_rows()
    data["field"] = dict(manifest=json.loads(status_scores.MANIFEST.read_bytes()), rows=public,
                         route=status_scores.confirm_route(public), groups=status_scores.study(public), interval=status_scores.interval(public))
    stress = status_scores.read_rows(status_scores.STRESS, stress=True)
    data["field"]["stress"] = dict(manifest=json.loads(status_scores.EXTRA_MANIFEST.read_bytes()),
                                   rows=stress, route=status_scores.confirm_route(stress, stress=True),
                                   groups=status_scores.study(stress, stress=True),
                                   interval=status_scores.interval(stress))
    return data


def build():
    # Keep the case study and its shareable views separate from arbitrary user CSV reports.
    html = render(report_data())
    insertions = {
        "<title>Decision report · JJM</title>": "<title>Incident review with AutoTrust JEV · JJM</title>",
        "</style>": (HERE / "study.css").read_text(encoding="utf8") + "</style>",
        "</noscript>": """</noscript>
<nav id="studies" aria-label="Experiments">
<a href="#incidents">Incident review</a><a href="#public">Public data</a><a href="#upgrade">Backend upgrade</a>
</nav>
<div id="upgradeTrial">""",
        '<div class="changes">': (HERE / "control.html").read_text(encoding="utf8") + '<div class="changes">',
        "<footer>": ("</div>" + (HERE / "incident.html").read_text(encoding="utf8")
                     + (HERE / "public.html").read_text(encoding="utf8") + "<footer>"),
        "</body>": "<script>\n" + (HERE / "study.js").read_text(encoding="utf8") + "</script>\n</body>",
    }
    for anchor, replacement in insertions.items():
        if html.count(anchor) != 1:
            raise ValueError(f"Unexpected report template at {anchor}")
        html = html.replace(anchor, replacement)
    return html


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="new HTML file")
    args = parser.parse_args()
    document = build()
    with Path(args.out).open("x", encoding="utf8", newline="\n") as out:
        out.write(document)
