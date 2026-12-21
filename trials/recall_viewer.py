"""Standalone timeline for simulated immediate, deferred and per-case review."""
from __future__ import annotations

import json
from math import isclose, isfinite
from pathlib import Path

from trials.desk_calculator import _hash, _input
from trials.feedback_viewer import COUNTS, HERE, RATES, _name, _script, _slider, _trend
from trials.verify_calculator import _menu

STREAMS = ("june", "repeat")
PATHS = ("base", "immediate", "wait", "case", "random", "gap", "selective")
FIELDS = (*COUNTS, "asks", "extra", "declines", "cards")


def _block(row, code):
    # Earlier packets only tracked example views outside the usual queue.
    if "cards" not in row:
        row = dict(row, cards=row["extra"] if code == "case" else 0)
    if any(type(row[k]) not in (float, int) or not isfinite(row[k]) or row[k] < 0 for k in FIELDS):
        raise ValueError("Expected nonnegative, finite mean counts and costs")
    n = row["n"]
    if (type(n) is not int or not 0 < n <= 50 or max(row["correct"], row["after"], row["reviews"]) > n
            or max(row["edits"], row["extra"]) > row["reviews"]
            or abs(row["after"] - row["correct"]) > row["edits"] + 1e-7
            or not isclose(row["after"] + row["residual"], n, abs_tol=1e-7)
            or row["declines"] > row["asks"] or row["asks"] > row["proposals"]
            or row["asks"] and code not in ("wait", "selective")
            or row["declines"] and code != "selective"
            or row["extra"] and code not in ("case", "random", "gap")
            or code == "case" and not row["extra"] <= row["cards"] <= row["reviews"]
            or code != "case" and row["cards"]):
        raise ValueError(f"Inconsistent case, request or action counts for {code}")
    return {k: row[k] for k in FIELDS}


def _payload(data):
    seeds, models = data["seeds"], data["models"]
    if type(seeds) is not int or seeds <= 0 or set(models) != set(STREAMS):
        raise ValueError("Missing streams or reviewer histories")
    public = {}
    for key in STREAMS:
        stream = models[key]
        n = stream["n"]
        if type(n) is not int or n <= 0 or set(stream["paths"]) != set(PATHS):
            raise ValueError("Invalid stream size or strategies")
        paths = {}
        for code in PATHS:
            path = stream["paths"][code]
            blocks = [_block(row, code) for row in path["blocks"]]
            if [b["n"] for b in blocks] != [min(50, n-i) for i in range(0, n, 50)]:
                raise ValueError("Incomplete or misaligned blocks")
            paths[code] = dict(name=_name(path), blocks=blocks)
        for i, base in enumerate(paths["base"]["blocks"]):
            for code, path in paths.items():
                row = path["blocks"][i]
                if not isclose(row["reviews"] - row["extra"], base["reviews"], abs_tol=1e-7):
                    raise ValueError("Extra checks must be included in total reviews")
                if code in ("random", "gap") and not isclose(
                    row["extra"], paths["case"]["blocks"][i]["extra"], abs_tol=1e-7
                ):
                    raise ValueError("Extra review budgets must be matched within each block")
        public[key] = dict(name=_name(stream), n=n, paths=paths)
    return json.dumps(public, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")


def write_viewer(path: Path, data: dict) -> Path:
    """Create a new HTML file with aggregate results, without source headlines or decisions."""
    path = Path(path)
    payload = _payload(data)
    streams = {k: data["models"][k]["name"] for k in STREAMS}
    paths = data["models"]["june"]["paths"]
    names = {k: paths[k]["name"] for k in PATHS}
    last = len(paths["base"]["blocks"])
    inputs = "".join(_input(k, label, seconds, "sec", 86400) for k, (label, seconds) in RATES.items())
    script = _script("recall_viewer.js")
    css = "\n".join((HERE / name).read_text(encoding="utf8")
                    for name in ("desk_calculator.css", "feedback_viewer.css"))
    css += """
.pick {grid-template-columns:1.25fr 1fr 1fr}
#costs {min-width:36rem}
#costs th:first-child {width:27%}
#delay {border-top:1px solid var(--rule);padding-top:.65rem}
#delay .note {margin-top:.35rem}
#delay button[aria-pressed=true] {background:var(--tint);border-color:var(--later)}
@media(max-width:44rem){.pick {grid-template-columns:1fr 1fr}}
@media(max-width:30rem){.pick {grid-template-columns:minmax(0,1fr)}}
"""
    html = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
 script-src 'sha256-{_hash(script)}'; style-src 'sha256-{_hash(css)}'">
<title>When to request approval · JJM</title><style>{css}</style></head>
<body>
<header><strong>JJM</strong><span>When to request approval</span><small>Offline simulation</small></header>
<main>
<h1>Should a draft wait for another match?</h1>
<p class="intro">Compare asking immediately with waiting until a similar headline arrives.
Each period averages {data["seeds"]:,} histories on its own set of headlines.
<b>All human actions are simulated.</b> No rules were deployed.</p>
<noscript>Enable JavaScript to compare the saved results offline.</noscript>
<div id="app" class="layout" hidden>
<section class="summary" aria-label="Cumulative comparison">
  <div class="pick">
    <label>Headline stream{_menu("model", streams, "june")}</label>
    <label>Selected strategy{_menu("choice", names, "wait")}</label>
    <label>Reference strategy{_menu("reference", names, "immediate")}</label>
  </div>
  <div class="pairs" role="group" aria-label="Suggested comparisons">
    <button type="button" data-pair="wait immediate">Wait vs immediate</button>
    <button type="button" data-pair="selective wait">Selective vs wait</button>
    <button type="button" data-pair="case random">Case vs random</button>
    <button type="button" data-pair="case gap">Case vs closest</button>
    <button type="button" data-pair="wait base">Wait vs baseline</button>
  </div>
{_slider(last)}
</section>
<aside class="controls" aria-label="Assumptions and strategies">
  <form id="inputs" aria-label="Time assumptions">
    <div class="heading"><h2>Time assumptions</h2><button id="restore" type="button">Reset</button></div>
    <fieldset><legend>Human time per action</legend>{inputs}
      {_input("reading", "Read a past example", 0, "sec", 86400)}
    </fieldset>
    <p class="note">The case strategy adds active reading time whenever an example appears, even in the
    usual queue. Each check is charged once. Random and close-call checks skip the reading step.</p>
    <div id="delay">
      {_input("asks", "Delay per mid-block request", 0, "sec", 86400)}
      <div class="presets" role="group" aria-label="Delay per mid-block request">
        <button type="button" data-delay="0">0 sec</button>
        <button type="button" data-delay="30">30 sec</button>
        <button type="button" data-delay="120">120 sec</button>
      </div>
      <p class="note">Extra waiting adds to serial time only. The reviewer’s inspection is already charged.</p>
    </div>
    <p id="problem" role="alert" hidden>Enter whole seconds from 0 to 86,400 to restore the comparison.</p>
    <p class="note">Changing times keeps all reviews, decisions and proposals fixed.</p>
    <a class="jump" href="#model">Back to comparison ↑</a>
  </form>
  <details class="about" open>
    <summary>How the strategies work</summary>
    <p id="streamInfo"></p>
    <p>JJM routes to JEV below 0.70. A match requires the original section and the draft’s exact condition.
    Permission to use a rule reveals no new label. Corrections enter memory only after a block ends.</p>
    <dl id="strategies"></dl>
    <p>The two comparison queues match the number of extra case checks in each block before feedback arrives.</p>
  </details>
</aside>
{_trend(last)}
<section id="ledger" class="ledger" aria-labelledby="allTitle">
  <h2 id="allTitle">All seven strategies</h2>
  <p id="through"></p>
  <div class="scroll" tabindex="0" role="region" aria-label="Times in minutes and accuracy in percent">
    <table id="costs"><thead><tr><th scope="col">Strategy</th><th scope="col">Human<br>min</th>
    <th scope="col">Machine<br>min</th><th scope="col">Delay<br>min</th><th scope="col">Serial<br>min</th>
    <th scope="col">Raw<br>%</th><th scope="col">After<br>%</th></tr></thead><tbody id="rows"></tbody></table>
  </div>
  <p class="note">Serial time adds human work, replayed machine costs and delay without overlap.
  Raw accuracy includes rule decisions. After checks shows accuracy before later repairs.</p>
  <h3>Where the time goes</h3>
  <p class="note">Mean counts and minutes. Checks include extra reviews. Proposal inspections include declines.</p>
  <table><thead><tr><th scope="col">Action</th><th scope="col" id="nameA"></th>
    <th scope="col" id="nameB"></th></tr></thead><tbody id="work"></tbody></table>
</section>
</div>
</main>
<footer>UCI News Aggregator · Fabio Gasparetti · CC BY 4.0 · Aggregate simulation results only</footer>
<script type="application/json" id="evidence">{payload}</script>
<script>{script}</script></body></html>
"""
    with path.open("x", encoding="utf8", newline="\n") as out:
        out.write(html)
    return path
