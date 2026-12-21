"""A self-contained simulation of review and reuse. No rule, label or story is embedded."""
from __future__ import annotations

from html import escape
import json
import math
from pathlib import Path

from trials.desk_calculator import _hash, _input
from trials.desk_data import PLAN

HERE = Path(__file__).parent
PATHS = {"base": "No rules", "screen": "Screened drafts", "all": "All drafts", "alert": "Alerts only"}


def _payload(data):
    """Allow only model names, counts, costs and ordered error flags into the page."""
    n, budget, models = data["n"], data["budget"], data["models"]
    if (type(n) is not int or n <= 0 or type(budget) is not int or not 0 <= budget <= n
            or set(models) != {"jev", "cpu"}):
        raise ValueError("Expected both title models and a valid review budget.")

    def seconds(value):
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError("Expected a nonnegative time in seconds.")
        return value

    public = {}
    for key in ("jev", "cpu"):
        model = models[key]
        name, proposed, screened = model["name"], model["proposals"], model["screened"]
        has_balance = "balance" in model["paths"]
        expected = set(PATHS) | ({"balance"} if has_balance else set())
        if (not isinstance(name, str) or not name.strip() or type(proposed) is not int
                or type(screened) is not int or not 0 <= screened <= proposed <= 8
                or model["paths"].keys() != expected):
            raise ValueError("Missing comparison or invalid proposal counts.")
        if (has_balance != ("balanced" in model) or
                has_balance and (type(model["balanced"]) is not int or not screened <= model["balanced"] <= proposed)):
            raise ValueError("The exploratory screen needs its own path and a consistent draft count.")
        paths = {}
        for code, row in model["paths"].items():
            flags = row["flags"]
            if (not isinstance(flags, (list, tuple)) or len(flags) != n
                    or any(type(x) is not int or x not in (0, 1) for x in flags)):
                raise ValueError("Each queue needs one binary error flag per story.")
            paths[code] = dict(flags=flags, machine_s=seconds(row["machine_s"]))
        if sum(paths["alert"]["flags"]) != sum(paths["base"]["flags"]):
            raise ValueError("Alerts can reorder reviews but cannot change the original answers.")
        public[key] = dict(name=name, proposals=proposed, screened=screened, paths=paths,
                           setup_s=seconds(model["setup_s"]), history_s=seconds(model["history_s"]))
        if has_balance:
            public[key]["balanced"] = model["balanced"]
    return json.dumps(public, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")


def write_calculator(path: Path, data: dict) -> Path:
    """Create a new offline HTML comparison without touching a live policy."""
    path = Path(path)
    payload = _payload(data)
    n, budget, rates = data["n"], data["budget"], PLAN["assumptions"]
    css = "\n".join((HERE / name).read_text(encoding="utf8")
                    for name in ("desk_calculator.css", "rules_calculator.css"))
    script = (HERE / "rules_calculator.js").read_text(encoding="utf8")
    models = "".join(f'<option value="{k}">{escape(data["models"][k]["name"])}</option>' for k in ("jev", "cpu"))
    options = "".join(f'<option value="{k}">{label}</option>' for k, label in PATHS.items() if k != "base")
    if any("balance" in model["paths"] for model in data["models"].values()):
        options += '<option value="balance">3-to-1 drafts</option>'
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
  script-src 'sha256-{_hash(script)}'; style-src 'sha256-{_hash(css)}'">
<title>When do draft rules save work? · JJM</title>
<style>{css}</style>
</head>
<body>
<header><strong>JJM</strong><span>Rule proposals</span><small>Offline simulation</small></header>
<main>
<h1>When do draft rules save work?</h1>
<p class="intro">Compare each title model with its own results on {n} Wikinews stories without rules.
<b>All proposals are drafts. This simulation cannot approve or apply them.</b>
Human work and repeat batches are estimates.</p>
<noscript>Enable JavaScript to calculate scenarios offline.</noscript>
<div class="layout" id="app" hidden>
<section class="summary" aria-label="Comparison with no rules">
  <div class="pick">
    <label>Title model<select id="model">{models}</select></label>
    <label>Compare with no rules<select id="choice">{options}</select></label>
  </div>
  <div class="metrics" role="status" aria-atomic="true">
    <div>Human time<strong id="human"></strong><span id="humanDiff"></span></div>
    <div>Serial completion<strong id="serial"></strong><span id="serialDiff"></span></div>
    <div>After review<strong id="accuracy"></strong><span id="accuracyDiff"></span></div>
  </div>
  <p id="summaryNote"></p>
</section>
<form id="inputs" aria-label="Costs and review assumptions">
  <div class="heading"><h2>Assumptions</h2><button id="restore" type="button">Reset</button></div>
  <fieldset><legend>Reuse</legend>
    <label class="field">Batches<input id="batches" type="number" min="1" max="10000" step="1" required value="1">
    <span>× {n}</span></label>
    <div class="presets"><button type="button" id="one">1 batch</button>
      <button type="button" id="ten">10 batches</button></div>
    {_input("seconds_per_rule", "Inspect one draft", 60, "sec", 86400)}
    <label class="check"><input type="checkbox" id="existing">Use existing labeled decision logs</label>
    <p class="note">Existing logs remove the cost of generating past predictions.
    Discovery, validation and inspection of every draft still count once.</p>
  </fieldset>
  <fieldset><legend>Review per batch</legend>
    {_input("reviews", "Stories to check", budget, "of " + str(n), n)}
    <input id="budget" type="range" min="0" max="{n}" value="{budget}" aria-label="Stories to check">
    <div class="presets"><button type="button" id="none">Check none</button>
      <button type="button" id="all">Check all</button></div>
    {_input("review_s", "Check one story", rates["review_s"], "sec", 86400)}
    {_input("correction_s", "Edit one answer", rates["correction_s"], "sec", 86400)}
    {_input("downstream_s", "Repair each miss", rates["downstream_s"], "sec", 86400)}
  </fieldset>
  <fieldset><legend>Reviewer performance</legend>
    {_input("fix_rate", "Errors fixed", rates["fix_rate"]*100, "%", 100)}
    {_input("spoil_rate", "Correct answers spoiled", rates["spoil_rate"]*100, "%", 100)}
    <button type="button" id="perfect">Try error-free review</button>
  </fieldset>
  <p id="problem" role="alert" hidden></p>
  <a class="jump" href="#model">Back to comparison ↑</a>
</form>
<section class="compare" aria-labelledby="compareTitle">
  <h2 id="compareTitle">Compare draft policies</h2>
  <p id="screenNote"></p>
  <p id="balanceNote" class="note" hidden><b>Exploratory 3-to-1 drafts</b> require at least two fixes,
  a majority of triggers fixed and at least three fixes per loss in historical validation.
  Zero losses also qualify when the first two conditions hold.</p>
  <table id="matrix"><thead><tr><th scope="col">Scenario</th><th scope="col">Raw match</th>
    <th scope="col">After review</th><th scope="col">Human time</th><th scope="col">Serial time</th></tr></thead>
    <tbody id="rows"></tbody></table>
  <p class="note">Select a scenario for details. Regular queues start with the smallest gaps between the
  top two original scores. Alerts move screened matches ahead without changing answers.
  Adjusting the review depth takes a longer or shorter prefix of each fixed queue.</p>
</section>
<section class="ledger" aria-labelledby="ledgerTitle">
  <h2 id="ledgerTitle">Check the numbers</h2>
  <p>Accuracy means agreement with historical section tags. Expected matches include review and
  exclude later repairs. Fractional counts are averages under your assumptions.</p>
  <table><thead><tr><th scope="col">Per batch</th><th scope="col" id="selected"></th>
    <th scope="col">No rules</th></tr></thead><tbody id="quality"></tbody></table>
  <table><thead><tr><th scope="col" id="horizon"></th><th scope="col" id="selectedTime"></th>
    <th scope="col">No rules</th></tr></thead><tbody id="timeRows"></tbody></table>
  <p class="note">The first cheaper batch count is the first number of comparable batches whose total
  beats no rules. A tie saves nothing. “Never” means recurring costs are at least as high.</p>
</section>
</div>
<details class="about"><summary>How the simulation works</summary>
  <p>The default strict screen requires at least two fixes, no lost matches and a majority of triggers fixed
  in validation. Every draft costs inspection time, including those the screen rejects.</p>
  <p>Each change costs editing time, even when it spoils a correct answer. Later repairs cover unreviewed
  errors, failed corrections and new mistakes. Serial completion adds machine and human time without overlap.
  Estimates assume stable workloads and exclude common model fitting, startup and file access.</p>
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
