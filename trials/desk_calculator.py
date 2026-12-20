"""Build a standalone review calculator from numeric desk-study results."""
from __future__ import annotations

import base64
import hashlib
import json
import math
from pathlib import Path

from trials.desk_data import PLAN

HERE = Path(__file__).parent
METHODS = {
    "S": "Small model", "H": "Always JEV", "R": "JJM at 0.70",
    "C": "Small model", "E": "Always JEV", "L": "JJM at 0.70",
}


def _payload(data):
    """Only ship queue flags and aggregate study numbers to the reader."""
    n, methods = data["n"], data["methods"]
    if type(n) is not int or n != PLAN["size"] or set(methods) != set(METHODS):
        raise ValueError("Expected all six methods on the full desk sample")
    public = {}
    for code in METHODS:
        row = methods[code]
        flags, calls, wrong = row["review_errors"], row["calls"], row["wrong"]
        if (len(flags) != n or any(type(x) is not int or x not in (0, 1) for x in flags)
                or type(wrong) is not int or sum(flags) != wrong):
            raise ValueError(f"Inconsistent review queue for {code}")
        if (type(calls) is not int or not 0 <= calls <= n or code in "HE" and calls != n
                or code in "SC" and calls != 0):
            raise ValueError(f"Invalid JEV call count for {code}")
        for key in ("machine_s", "fit_s"):
            s = row[key]
            if type(s) not in (float, int) or not math.isfinite(s) or s < 0 or key == "machine_s" and s == 0:
                raise ValueError(f"Invalid {key} for {code}")
        public[code] = {k: row[k] for k in ("machine_s", "fit_s", "wrong", "calls", "review_errors")}
    return json.dumps(public, allow_nan=False, separators=(",", ":"))


def _hash(source):
    return base64.b64encode(hashlib.sha256(source.encode()).digest()).decode()


def _input(key, label, value, unit, limit):
    return f"""<label class="field">{label}
      <input id="{key}" type="number" min="0" max="{limit}" step="1" required value="{value:g}">
      <span>{unit}</span></label>"""


def _options(selected):
    return "".join(
        f'<option value="{k}"{" selected" if k == selected else ""}>{name} · '
        f'{"title" if k in "SHR" else "title + excerpt"}</option>'
        for k, name in METHODS.items()
    )


def write_calculator(path: Path, data: dict) -> Path:
    """Create one new offline HTML. Inputs use the first-round queue order for each method."""
    path = Path(path)
    payload = _payload(data)
    css = (HERE / "desk_calculator.css").read_text(encoding="utf8")
    script = (HERE / "desk_calculator.js").read_text(encoding="utf8")
    n, budget, a = data["n"], PLAN["reviews"], PLAN["assumptions"]
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
  script-src 'sha256-{_hash(script)}'; style-src 'sha256-{_hash(css)}'">
<title>Review time calculator · JJM News Desk</title>
<style>{css}</style>
</head>
<body>
<header><strong>JJM</strong><span>News desk</span><small>Offline calculator</small></header>
<main>
<h1>How much work is left after routing?</h1>
<p class="intro">Compare six ways to sort {n} Wikinews articles. Machine times are medians of three runs.
Errors and JEV calls come from the first run. <b>Human times are estimates</b> based on your settings.</p>
<noscript>Enable JavaScript to calculate scenarios locally. This file makes no network requests.</noscript>
<div class="layout" id="app" hidden>
<section class="summary" aria-label="Time and error comparison">
  <div class="pick">
    <label>Selected approach<select id="choice">{_options("L")}</select></label>
    <button type="button" id="swap" aria-label="Swap selected and reference approaches">Swap</button>
    <label>Reference approach<select id="reference">{_options("H")}</select></label>
  </div>
  <div class="pairs" role="group" aria-label="Suggested comparisons">
    <button type="button" data-pair="LH">Study default</button>
    <button type="button" data-pair="LE">Routing with excerpts</button>
    <button type="button" data-pair="RH">Routing on titles</button>
    <button type="button" data-pair="LR">Adding excerpts to JJM</button>
  </div>
  <div class="metrics" role="status" aria-atomic="true">
    <div>Active human time<strong id="human"></strong><span id="humanDiff"></span></div>
    <div>Serial completion<strong id="serial"></strong><span id="serialDiff"></span></div>
    <div>Errors after review<strong id="left"></strong><span id="leftDiff"></span></div>
  </div>
  <p id="summaryNote"></p>
</section>
<form id="inputs" aria-label="Review assumptions">
  <div class="heading"><h2>Assumptions</h2><button type="button" id="restore">Reset</button></div>
  <fieldset><legend>Review budget</legend>
    {_input("reviews", "Articles to review", budget, "of " + str(n), n)}
    <input type="range" id="budget" aria-label="Articles to review" min="0" max="{n}" value="{budget}">
    <div class="presets"><button type="button" id="none">Review none</button>
      <button type="button" id="all">Review all</button></div>
  </fieldset>
  <fieldset><legend>Time per action</legend>
    {_input("review_s", "Inspect an article", a["review_s"], "sec", 86400)}
    {_input("correction_s", "Change a decision", a["correction_s"], "sec", 86400)}
    {_input("downstream_s", "Repair a later error", a["downstream_s"], "sec", 600)}
    <input type="range" id="repair" aria-label="Seconds per later repair, up to ten minutes" min="0" max="600"
      value="{a["downstream_s"]}">
    <div class="scale"><span>0 min</span><span>10 min</span></div>
  </fieldset>
  <fieldset><legend>Reviewer accuracy</legend>
    {_input("fix_rate", "Errors fixed", 100*a["fix_rate"], "%", 100)}
    {_input("spoil_rate", "Correct answers spoiled", 100*a["spoil_rate"], "%", 100)}
    <button type="button" id="perfect">Try error-free review</button>
  </fieldset>
  <label class="check"><input type="checkbox" id="fit">Include one-time training in serial completion</label>
  <p id="problem" role="alert" hidden></p>
  <a class="jump" href="#choice">Back to comparison ↑</a>
</form>
<section class="compare" aria-labelledby="overview">
  <h2 id="overview">Where the time goes</h2>
  <p>Select a row to compare it with the reference above. The bars show expected human time.</p>
  <div class="legend"><span>Inspection</span><span>Changes</span><span>Later repairs</span></div>
  <div id="rows"></div>
  <p class="note">Serial time adds machine time and any training charge to human time.
  Errors left include mistakes introduced during review, before later repairs.</p>
</section>
<section class="ledger" aria-labelledby="detail">
  <h2 id="detail">Check the numbers</h2>
  <p>Estimated counts can be fractional. Times are rounded after calculation.</p>
  <table>
    <thead><tr><th scope="col">Per batch</th><th scope="col" id="selected"></th>
      <th scope="col" id="baseline"></th></tr></thead>
    <tbody id="totals"></tbody>
  </table>
  <h3>When do the two approaches take the same time?</h3>
  <p id="crossing"></p>
  <h3>Is the review worth doing?</h3>
  <p id="reviewGain"></p>
  <h3>How fast would manual sorting need to be?</h3>
  <p id="manual"></p>
</section>
</div>
<details class="about"><summary>How this calculation works</summary>
  <p><b>Measured.</b> Machine time is the median of three warm, sequential runs.
  Counts use the first run. A mistake means the chosen section differed from the community tag.
  The models saw either a title or a title with up to {PLAN["lead_cap"]} characters of article text.
  Five articles had no usable excerpt. JJM asks AutoTrust JEV when the small model’s top score is below 0.70.</p>
  <p><b>Review order.</b> The queue starts with close calls, ranked by the gap between the two highest
  scores. Every fifth slot samples a wider gap while those cases last. The ordering stays fixed as you
  change the budget. A queued mistake still needs a person to correct it.</p>
  <p><b>Estimated work.</b> Each inspection takes time. So does each change, even one that spoils a correct
  answer. Later repairs apply to all errors left after review. Fractional counts are expectations.
  The estimates use no measured review times. Serial totals assume no overlap and exclude setup, warm-up and queue preparation.</p>
</details>
</main>
<footer>Wikinews contributors via MegaRhyme · CC BY 2.5 · Derived results for {n} articles</footer>
<script type="application/json" id="evidence">{payload}</script>
<script>{script}</script>
</body></html>
"""
    with path.open("x", encoding="utf8", newline="\n") as out:
        out.write(html)
    return path
