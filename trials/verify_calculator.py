"""Build the offline verification comparison from aggregate costs and ordered error/priority flags."""
from __future__ import annotations

from collections import Counter
from html import escape
import json
import math
from pathlib import Path

from trials.desk_calculator import _hash, _input
from trials.desk_data import PLAN as DESK_PLAN

HERE = Path(__file__).parent
CODES = "TAMCGD"
QUEUES = {"mixed": "Mixed", "gap": "Gap", "risk": "Risk", "value": "Value"}


def _payload(data):
    """Different queues must be permutations of the same outcomes for each method."""
    n, budget, methods = data["n"], data["budget"], data["methods"]
    if (type(n) is not int or n <= 0 or type(budget) is not int or not 0 <= budget <= n
            or set(methods) != set(CODES)):
        raise ValueError("Incomplete verification comparison or invalid review budget")
    public, priorities = {}, set()
    for key in CODES:
        row = methods[key]
        if not isinstance(row["name"], str) or not row["name"].strip():
            raise ValueError("Missing method name")
        seconds = row["machine_s"]
        if (type(seconds) not in (float, int) or not math.isfinite(seconds) or seconds < 0
                or type(row["reads"]) is not int or not 0 <= row["reads"] <= n
                or type(row["calls"]) is not int or row["calls"] < 0 or type(row["wrong"]) is not int):
            raise ValueError(f"Invalid costs or counts for {key}")
        if set(row["queues"]) != set(QUEUES):
            raise ValueError(f"Incomplete queues for {key}")
        previous = None
        for flags in row["queues"].values():
            if (not isinstance(flags, (list, tuple)) or len(flags) != n
                    or any(not isinstance(pair, (list, tuple)) or len(pair) != 2
                           or any(type(x) is not int or x not in (0, 1) for x in pair) for pair in flags)):
                raise ValueError(f"Invalid error or priority flags for {key}")
            totals = Counter(map(tuple, flags))
            if sum(x for x, _ in flags) != row["wrong"] or previous is not None and previous != totals:
                raise ValueError(f"Inconsistent queues for {key}")
            previous = totals
            priorities.add(sum(p for _, p in flags))
        public[key] = {k: row[k] for k in ("name", "machine_s", "reads", "calls", "wrong", "queues")}
    if len(priorities) != 1:
        raise ValueError("Priority counts changed between methods")
    return json.dumps(public, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")


def _menu(key, choices, selected):
    options = "".join(f'<option value="{k}"{" selected" if k == selected else ""}>{escape(label)}</option>'
                      for k, label in choices.items())
    return f'<select id="{key}">{options}</select>'


def write_calculator(path: Path, data: dict) -> Path:
    """Create a new self-contained report. Do not embed story text or labels."""
    path = Path(path)
    payload = _payload(data)
    names = {k: data["methods"][k]["name"] for k in CODES}
    css = "\n".join((HERE / name).read_text(encoding="utf8")
                    for name in ("desk_calculator.css", "verify_calculator.css"))
    script = (HERE / "verify_calculator.js").read_text(encoding="utf8")
    n, budget, rates = data["n"], data["budget"], DESK_PLAN["assumptions"]
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
  script-src 'sha256-{_hash(script)}'; style-src 'sha256-{_hash(css)}'">
<title>Which articles should people check? · JJM</title>
<style>{css}</style>
</head>
<body>
<header><strong>JJM</strong><span>Verification study</span><small>Offline calculator</small></header>
<main>
<h1>Which articles should people check?</h1>
<p class="intro">Compare six ways to classify {n} Wikinews stories and four ways to choose what to review.
<b>All times are estimates.</b> Machine time combines timed operations. Human time uses your assumptions.</p>
<noscript>Enable JavaScript to compare scenarios locally. No network connection is needed.</noscript>
<div class="layout" id="app" hidden>
<section class="summary" aria-label="Estimated differences">
  <div class="pick">
    <div><label>Selected method{_menu("choice", names, "G")}</label>
      <label>Selected queue{_menu("queue", QUEUES, "risk")}</label></div>
    <button id="swap" type="button" aria-label="Swap the two methods and queues">Swap</button>
    <div><label>Reference method{_menu("reference", names, "T")}</label>
      <label>Reference queue{_menu("refQueue", QUEUES, "mixed")}</label></div>
  </div>
  <div class="pairs" role="group" aria-label="Suggested comparisons">
    <button type="button" data-pair="G risk T mixed">Gain vs titles</button>
    <button type="button" data-pair="G risk G mixed">Risk vs mixed</button>
    <button type="button" data-pair="G value G risk">Value vs risk</button>
    <button type="button" data-pair="G risk A mixed">Earlier selector</button>
    <button type="button" data-pair="G risk C risk">Gain vs change</button>
  </div>
  <div class="metrics" role="status" aria-atomic="true">
    <div>Active human time<strong id="human"></strong><span id="humanDiff"></span></div>
    <div>Serial completion<strong id="serial"></strong><span id="serialDiff"></span></div>
    <div>After-review accuracy<strong id="accuracy"></strong><span id="accuracyDiff"></span></div>
  </div>
  <p id="summaryNote"></p><p id="accessNote"></p>
</section>
<form id="inputs" aria-label="Review and repair assumptions">
  <div class="heading"><h2>Assumptions</h2><button id="restore" type="button">Reset</button></div>
  <fieldset><legend>Human review</legend>
    {_input("reviews", "Articles to check", budget, "of " + str(n), n)}
    <input type="range" id="budget" min="0" max="{n}" value="{budget}" aria-label="Articles to check">
    <div class="presets"><button type="button" id="none">Check none</button>
      <button id="all" type="button">Check all</button></div>
    {_input("review_s", "Inspect one decision", rates["review_s"], "sec", 86400)}
    {_input("correction_s", "Change a decision", rates["correction_s"], "sec", 86400)}
  </fieldset>
  <fieldset><legend>Reviewer accuracy</legend>
    {_input("fix_rate", "Errors fixed", rates["fix_rate"]*100, "%", 100)}
    {_input("spoil_rate", "Correct answers spoiled", rates["spoil_rate"]*100, "%", 100)}
    <button type="button" id="perfect">Try error-free review</button>
  </fieldset>
  <fieldset><legend>Later repairs</legend>
    {_input("downstream_s", "Per remaining error", rates["downstream_s"], "sec", 86400)}
    {_input("extra_s", "Extra per priority error", 0, "sec", 86400)}
    <div class="presets"><button type="button" id="flat">Flat cost</button>
      <button type="button" id="priority">Add 12 min</button></div>
    <p id="priorityTotal" class="note"></p>
    <p class="note">Priority is synthetic. A hash assigned it to 20% of the stories before scoring.</p>
  </fieldset>
  <fieldset><legend>Article access</legend>
    <label class="field">Fetch one body<input id="fetch_s" type="number" required min="0" max="86400"
      value="0" step="any"><span>sec</span></label>
    <p class="note">This adds serial time for each body opened. It does not add human work.</p>
  </fieldset>
  <p id="problem" role="alert" hidden></p>
  <a class="jump" href="#choice">Back to comparison ↑</a>
</form>
<section class="compare" aria-labelledby="matrixTitle">
  <h2 id="matrixTitle">Compare all 24 combinations</h2>
  <p>Choose a cell to change the method and queue. The dark cell is your selection. A dashed outline marks the reference.</p>
  <label class="measure">Show <select id="measure">
    <option value="human_s">Human minutes</option><option value="serial_s">Serial minutes</option>
    <option value="accuracy">After-review accuracy (%)</option><option value="unrepaired">Errors left</option>
    <option value="priority_left">Priority errors left</option>
  </select></label>
  <table id="matrix"><thead><tr><th scope="col">Method</th>
    {''.join(f'<th scope="col">{label}</th>' for label in QUEUES.values())}
  </tr></thead><tbody id="rows"></tbody></table>
  <p class="note"><b>Mixed</b> combines close calls and spot checks. <b>Gap</b> puts the closest calls first.
  <b>Risk</b> starts with the highest estimated chance of error. <b>Value</b> weighs expected repair work
  using 15 minutes for a priority error and 3 for any other. Changing costs here leaves the original queues fixed.</p>
</section>
<section class="ledger" aria-labelledby="ledgerTitle">
  <h2 id="ledgerTitle">Check the numbers</h2>
  <p>Fractional counts are expectations. Accuracy estimates use the study labels after modeled review
  and before later repairs.</p>
  <table><thead><tr><th scope="col">Per batch</th><th scope="col" id="selected"></th>
    <th scope="col" id="baseline"></th></tr></thead><tbody id="totals"></tbody></table>
  <h3>Who reads the article?</h3>
  <p>The title-only and earlier selector methods ask JEV once per story. The earlier selector reads the body
  when the small title model scores below 0.70. The close-call method opens 20 bodies and sends their leads
  for a second answer. Change, gain and challenge screen all {n} bodies locally and send just 20 passages
  for second answers. The human review budget is separate.</p>
</section>
</div>
<details class="about"><summary>How time and accuracy are estimated</summary>
  <p>Each review takes inspection time. Every change takes edit time, including one that spoils a correct
  answer. Later repairs cover errors outside the queue, uncorrected errors and new mistakes.
  A priority error incurs both the base cost and the extra charge.</p>
  <p>Serial completion adds human work, estimated machine time and extra retrieval time without overlap.
  No complete workflow was timed. Machine estimates exclude fitting and calibration.
  We assume the reviewer can use the evidence already available.</p>
</details>
</main>
<footer>Wikinews contributors via MegaRhyme · CC BY 2.5 · Derived counts only</footer>
<script type="application/json" id="evidence">{payload}</script>
<script>{script}</script>
</body></html>
"""
    with path.open("x", encoding="utf8", newline="\n") as out:
        out.write(html)
    return path
