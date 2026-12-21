"""Generate the offline evidence study calculator from counts and queue flags only."""
from __future__ import annotations

import json
import math
from pathlib import Path

from trials.desk_calculator import _hash, _input
from trials.evidence_data import BUDGET, N, PLAN

HERE = Path(__file__).parent
METHODS = {
    "T": "Title only", "L": "Always lead", "P": "Always passage",
    "A": "Selective passage", "F": "Selective lead", "R": "Routed passage",
}


def _payload(data):
    """Do not include raw articles, profile data or labels in the public report."""
    methods = data["methods"]
    if type(data["n"]) is not int or data["n"] != N or set(methods) != set(METHODS):
        raise ValueError("Expected the complete six-method evidence study")
    public = {}
    for k in METHODS:
        row = methods[k]
        for key in ("machine_s", "fit_s"):
            value = row[key]
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError(f"Invalid {key} for {k}")
        if not row["machine_s"]:
            raise ValueError(f"Missing machine time for {k}")
        if (type(row["reads"]) is not int or not 0 <= row["reads"] <= N
                or type(row["calls"]) is not int or row["calls"] < 0):
            raise ValueError(f"Invalid body or JEV count for {k}")
        flags = row["review_errors"]
        if (not isinstance(flags, list) or len(flags) != N or any(type(v) is not int or v not in (0, 1) for v in flags)
                or type(row["wrong"]) is not int or row["wrong"] != sum(flags)):
            raise ValueError(f"Inconsistent review queue for {k}")
        public[k] = {key: row[key] for key in ("machine_s", "fit_s", "wrong", "reads", "calls", "review_errors")}
    return json.dumps(public, allow_nan=False, separators=(",", ":"))


def _options(selected):
    return "".join(f'<option value="{k}"{" selected" if k == selected else ""}>{name}</option>'
                   for k, name in METHODS.items())


def write_calculator(path: Path, data: dict) -> Path:
    """Write to an unused filename. Each method must supply review flags in queue order."""
    path = Path(path)
    payload = _payload(data)
    css = "\n".join((HERE / name).read_text(encoding="utf8")
                    for name in ("desk_calculator.css", "evidence_calculator.css"))
    script = (HERE / "evidence_calculator.js").read_text(encoding="utf8")
    terms = PLAN["assumptions"]
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
  script-src 'sha256-{_hash(script)}'; style-src 'sha256-{_hash(css)}'">
<title>When is reading more worth it? · JJM</title>
<style>{css}</style>
</head>
<body>
<header><strong>JJM</strong><span>Evidence study</span><small>Offline calculator</small></header>
<main>
<h1>When is reading more worth it?</h1>
<p class="intro">Compare six ways to sort {N} Wikinews articles from 2013–14. We timed the models with articles already in memory.
<b>You set the time to fetch an article, review a decision and repair mistakes.</b></p>
<noscript>Enable JavaScript to explore these scenarios offline. The page makes no network requests.</noscript>
<div class="layout" id="app" hidden>
<section class="summary" aria-label="Scenario comparison">
  <div class="pick">
    <label>Selected approach<select id="choice">{_options("A")}</select></label>
    <button type="button" id="swap" aria-label="Swap selected and reference approaches">Swap</button>
    <label>Reference approach<select id="reference">{_options("L")}</select></label>
  </div>
  <div class="pairs" role="group" aria-label="Suggested comparisons">
    <button type="button" data-pair="AL">Study default</button>
    <button type="button" data-pair="AT">Compare with titles</button>
    <button type="button" data-pair="PL">Open every article</button>
    <button type="button" data-pair="AF">Open selectively</button>
    <button type="button" data-pair="RL">Test routing</button>
  </div>
  <div class="metrics" role="status" aria-atomic="true">
    <div>Active human time<strong id="human"></strong><span id="humanDiff"></span></div>
    <div>Serial completion<strong id="serial"></strong><span id="serialDiff"></span></div>
    <div>Errors after review<strong id="residual"></strong><span id="residualDiff"></span></div>
  </div>
  <p id="summaryNote"></p>
</section>

<form id="inputs" aria-label="Estimated costs and review rates">
  <div class="heading"><h2>Assumptions</h2><button type="button" id="restore">Reset</button></div>
  <fieldset><legend>Retrieval</legend>
    <label class="field">Fetch one article
      <input type="number" id="fetch_s" min="0" max="86400" step="any" required value="0"><span>sec</span></label>
    <div class="presets">
      <button type="button" data-fetch="0">0 s</button>
      <button type="button" data-fetch="0.25">0.25 s</button>
      <button type="button" data-fetch="1">1 s</button>
      <button type="button" data-fetch="5">5 s</button>
    </div>
    <p class="note">Add a delay for each article body opened. This changes serial time only.</p>
  </fieldset>
  <fieldset><legend>Review budget</legend>
    {_input("reviews", "Articles to review", BUDGET, "of " + str(N), N)}
    <input type="range" id="budget" min="0" max="{N}" value="{BUDGET}" aria-label="Articles to review">
    <div class="presets"><button type="button" id="none">Review none</button>
      <button type="button" id="all">Review all</button></div>
  </fieldset>
  <fieldset><legend>Human time per action</legend>
    {_input("review_s", "Inspect a decision", terms["review_s"], "sec", 86400)}
    {_input("correction_s", "Change a decision", terms["correction_s"], "sec", 86400)}
    {_input("downstream_s", "Repair a later error", terms["downstream_s"], "sec", 600)}
    <input type="range" id="repair" min="0" max="600" value="{terms["downstream_s"]}"
      aria-label="Seconds per later repair">
    <div class="scale"><span>0 min</span><span>10 min</span></div>
  </fieldset>
  <fieldset><legend>Reviewer accuracy</legend>
    {_input("fix_rate", "Errors fixed", terms["fix_rate"]*100, "%", 100)}
    {_input("spoil_rate", "Correct answers spoiled", terms["spoil_rate"]*100, "%", 100)}
    <button type="button" id="perfect">Try error-free review</button>
  </fieldset>
  <label class="check"><input type="checkbox" id="fit">Charge one-time model fitting to this batch</label>
  <p id="problem" role="alert" hidden></p>
  <a class="jump" href="#choice">Back to comparison ↑</a>
</form>

<section class="compare" aria-labelledby="chartHeading">
  <h2 id="chartHeading">Where the time goes</h2>
  <p>Choose a row to compare it with your reference. Bars show total time if each step waits for the last.</p>
  <div class="legend"><span>Machine + fitting</span><span>Added retrieval</span><span>Human work</span></div>
  <div id="rows"></div>
  <p class="note">All six approaches use the title. A lead is the opening text. A passage is chosen from up to
  {PLAN['candidates']} extracts. Selective approaches open the article when the title classifier scores below
  {PLAN['source']['threshold']:.2f}. Only the routed approach also skips JEV on the articles it leaves closed.</p>
  <h3>How much can a fetch cost?</h3>
  <p id="fetchPoint"></p>
</section>

<section class="ledger" aria-labelledby="detail">
  <h2 id="detail">Check the numbers</h2>
  <p>Machine times are medians of three runs. Error counts and review queues use the first run.
  Estimates can be fractional. We round only for display.</p>
  <table>
    <thead><tr><th scope="col">Per batch</th><th scope="col" id="selected"></th>
      <th scope="col" id="baseline"></th></tr></thead>
    <tbody id="totals"></tbody>
  </table>
  <h3>When would human time be equal?</h3>
  <p id="repairPoint"></p>
  <h3>Is review worth the time?</h3>
  <p id="reviewGain"></p>
</section>
</div>
<details class="about"><summary>How this calculation works</summary>
  <p><b>Machine time.</b> The timed batch includes evidence selection, inference and queue construction on
  in-memory records. It excludes source verification, model fitting, warm-up, scoring and file output.
  Charge fitting once if a classifier needs training. The title-only and always-lead approaches require no fit.</p>
  <p><b>Review queue.</b> An error is a mismatch with the article’s community tag. Close decisions come first,
  with a wider-gap spot check every fifth slot while those cases last. The default {BUDGET} reviews include
  three spot checks. Changing the budget takes more or fewer items from each method’s saved queue.</p>
  <p><b>Human time.</b> Inspecting each
  decision takes time, even if it was right. Each edit also takes time, including a change that spoils a
  correct answer. Errors after review include missed errors and new mistakes, before later repairs.</p>
  <p><b>Serial completion.</b> Add machine time, any fitting and retrieval charges, and estimated human work
  including later repairs. This assumes no overlap. We measured neither reviewer productivity nor retrieval delays.</p>
</details>
</main>
<footer>Wikinews contributors via MegaRhyme · CC BY 2.5 · Derived results for {N} articles</footer>
<script type="application/json" id="evidence">{payload}</script>
<script>{script}</script>
</body></html>
"""
    with path.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(html)
    return path
