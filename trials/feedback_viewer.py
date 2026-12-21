"""Generate the offline feedback simulation viewer from aggregate block counts only."""
from __future__ import annotations

import json
from math import isclose, isfinite
from pathlib import Path

from trials.desk_calculator import _hash, _input
from trials.verify_calculator import _menu

HERE = Path(__file__).parent
MODELS = ("cpu", "jev", "route")
PATHS = ("base", "eager", "checked", "guarded", "limited", "frozen")
COUNTS = ("n", "correct", "after", "reviews", "edits", "residual", "proposals", "retired", "active", "machine_s")
RATES = {
    "reviews": ("Check a headline", 15),
    "edits": ("Change an answer", 30),
    "residual": ("Repair a later error", 180),
    "proposals": ("Inspect a proposal", 60),
    "retired": ("Inspect a retirement", 30),
}


def _block(row):
    n, reviews = row["n"], row["reviews"]
    if (type(n) is not int or n <= 0 or type(reviews) is not int or not 0 <= reviews <= n
            or any(type(row[k]) not in (float, int) or not isfinite(row[k]) or row[k] < 0 for k in COUNTS)
            or max(row["correct"], row["after"]) > n or row["proposals"] > 1
            or row["edits"] > reviews or abs(row["after"] - row["correct"]) > row["edits"] + 1e-7
            or not isclose(row["after"] + row["residual"], n, abs_tol=1e-7)):
        raise ValueError("Inconsistent feedback counts or machine costs")
    return {key: row[key] for key in COUNTS}


def _name(obj):
    name = obj["name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Missing classifier or strategy name")
    return name


def _payload(data):
    n, seeds, models = data["n"], data["seeds"], data["models"]
    if (type(n) is not int or n <= 0 or type(seeds) is not int or seeds <= 0
            or set(models) != set(MODELS)):
        raise ValueError("Incomplete feedback study")
    sizes = None
    result = {}
    for key in MODELS:
        model = models[key]
        if set(model["paths"]) != set(PATHS):
            raise ValueError("Expected six strategies per classifier")
        paths = {}
        for code in PATHS:
            path = model["paths"][code]
            blocks = [_block(row) for row in path["blocks"]]
            counts = [b["n"] for b in blocks]
            if sum(counts) != n or sizes is not None and counts != sizes:
                raise ValueError("Block sizes must match across the study")
            sizes = counts
            paths[code] = dict(name=_name(path), blocks=blocks)
        result[key] = dict(name=_name(model), paths=paths)
    return json.dumps(result, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")


def _script(name):
    """Inline the shared timeline helpers before computing the standalone script hash."""
    source = (HERE / name).read_text(encoding="utf8")
    timeline = (HERE / "timeline.js").read_text(encoding="utf8")
    return source.replace("/* include timeline.js */", timeline.rstrip("\n"))


def _slider(last):
    return f"""  <label for="block" id="period"></label>
  <div class="timeline">
    <button id="prev" type="button" aria-label="Previous block">−</button>
    <input type="range" id="block" min="1" max="{last}" value="{last}" step="1">
    <button id="next" type="button" aria-label="Next block">+</button>
  </div>
  <div class="metrics" id="metrics" role="status" aria-atomic="true">
    <div>Raw accuracy<strong id="raw"></strong><span id="rawDiff"></span></div>
    <div>After checks<strong id="post"></strong><span id="postDiff"></span></div>
    <div>Human time<strong id="human"></strong><span id="humanDiff"></span></div>
    <div>Serial total<strong id="serial"></strong><span id="serialDiff"></span></div>
  </div>
  <p id="summaryNote"></p>"""


def _trend(last):
    return f"""<section class="compare" id="compare" aria-labelledby="trendTitle">
  <div class="heading">
    <h2 id="trendTitle">Cumulative difference</h2>
    <label>Measure <select id="measure">
      <option value="human">Human minutes</option><option value="serial">Serial minutes</option>
      <option value="raw">Raw accuracy (points)</option><option value="post">After checks (points)</option>
    </select></label>
  </div>
  <p id="guide"></p>
  <div class="plot" aria-hidden="true">
    <div class="axis"><span id="upper"></span><span>0</span><span id="lower"></span></div>
    <svg id="trend" viewBox="0 0 600 160" preserveAspectRatio="none"></svg>
    <div class="scale"><span>Block 1</span><span id="last">Block {last}</span></div>
  </div>
  <p id="point" role="status"></p>
  <details><summary>Values at each block</summary>
    <table><thead><tr><th scope="col">Block</th><th scope="col">Headlines</th>
      <th scope="col" id="lineA"></th><th scope="col" id="lineB"></th><th scope="col">Difference</th>
    </tr></thead><tbody id="history"></tbody></table>
  </details>
</section>"""


def write_viewer(path: Path, data: dict) -> Path:
    """Write a new standalone HTML file without changing any saved decisions."""
    path = Path(path)
    payload = _payload(data)
    models = {code: data["models"][code]["name"] for code in MODELS}
    paths = data["models"]["cpu"]["paths"]
    names = {code: paths[code]["name"] for code in PATHS}
    last = len(paths["base"]["blocks"])
    css = "\n".join((HERE / name).read_text(encoding="utf8")
                    for name in ("desk_calculator.css", "feedback_viewer.css"))
    script = _script("feedback_viewer.js")
    inputs = "".join(_input(key, label, seconds, "sec", 86400) for key, (label, seconds) in RATES.items())
    html = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
 script-src 'sha256-{_hash(script)}'; style-src 'sha256-{_hash(css)}'">
<title>Learning from corrections · JJM</title><style>{css}</style></head>
<body>
<header><strong>JJM</strong><span>Learning from corrections</span><small>Offline simulation</small></header>
<main>
<h1>Do corrections save work later?</h1>
<p class="intro">Follow {data["n"]:,} UCI News Aggregator headlines in order. Results average
{data["seeds"]:,} simulation seeds. <b>Reviewers and rule changes are simulated.</b> No rules were deployed.</p>
<noscript>Enable JavaScript to explore these results offline.</noscript>
<div id="app" class="layout" hidden>
<section class="summary" aria-label="Cumulative comparison">
  <div class="pick">
    <label>Classifier{_menu("model", models, "cpu")}</label>
    <label>Selected strategy{_menu("choice", names, "guarded")}</label>
    <label>Reference strategy{_menu("reference", names, "base")}</label>
  </div>
{_slider(last)}
</section>
<aside class="controls" aria-label="Assumptions and strategies">
<form id="inputs" aria-label="Work assumptions">
  <div class="heading"><h2>Human time</h2><button id="restore" type="button">Reset</button></div>
  <fieldset><legend>Seconds per action</legend>{inputs}</fieldset>
  <p id="problem" role="alert" hidden>Enter whole seconds from 0 to 86,400 to restore the comparison.</p>
  <p class="note">These are assumptions. Changing times leaves the decisions, review rates and rule history fixed.</p>
  <p class="note">Serial time adds human work and estimated machine time without overlap.</p>
  <a class="jump" href="#model">Back to comparison ↑</a>
</form>
<details class="about" open>
  <summary>How the strategies work</summary>
  <p id="modelNote"></p>
  <p>Each block sends the 10% of headlines with the closest original scores to a simulated reviewer.
  Where enabled, later repairs return labels after two more blocks. Each block can propose at most
  one rule. A new rule starts in the next block.</p>
  <dl id="strategies"></dl>
</details>
</aside>
{_trend(last)}
<section id="ledger" class="ledger" aria-labelledby="allTitle">
  <h2 id="allTitle">All strategies</h2>
  <p id="through"></p>
  <div class="scroll" tabindex="0" role="region" aria-label="Strategy costs and accuracy">
    <table id="costs"><thead><tr><th scope="col">Strategy</th><th scope="col">Human<br>min</th>
    <th scope="col">Machine<br>min</th><th scope="col">Serial<br>min</th>
    <th scope="col">Raw<br>%</th><th scope="col">After<br>%</th></tr></thead><tbody id="rows"></tbody></table>
  </div>
  <p class="note">Raw accuracy uses the answer before a human check, including any rules already applied.
  After checks shows accuracy before later repairs.</p>
  <details><summary>Where the human time goes</summary>
    <p>Each cell gives the mean action count and its cost in minutes.</p>
    <table><thead><tr><th scope="col">Action</th><th scope="col" id="nameA"></th>
      <th scope="col" id="nameB"></th></tr></thead><tbody id="work"></tbody></table>
  </details>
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
