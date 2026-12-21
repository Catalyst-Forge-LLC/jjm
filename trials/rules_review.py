"""Build a self-contained editorial review draft from an offline proposal packet."""
from __future__ import annotations

from html import escape
from pathlib import Path
import re

from trials.desk_calculator import _hash

ACTIONS = ("pending", "approve", "reject", "defer")


def _text(value):
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise ValueError("Missing or invalid proposal text")
    return escape(value)


def _evidence(period, counts):
    n, fixes, losses = (counts[key] for key in ("n", "fixes", "losses"))
    if any(type(x) is not int or x < 0 for x in (n, fixes, losses)) or fixes + losses > n:
        raise ValueError(f"Invalid evidence counts for {period}")
    net = fixes - losses
    delta = f"{net:+d}" if net else "0"
    return f"""<tr><th scope="row">{period}</th><td>{n}</td><td>{fixes}</td><td>{losses}</td>
<td><strong>{delta}</strong></td></tr>"""


def _example(example):
    title, answer, tag, period = (_text(example[k]) for k in ("title", "choice", "tag", "period"))
    status = ('<b class="match">Original match</b>' if answer == tag
              else '<b class="miss">Original miss</b>')
    return f"""<li><div class="meta">{period} · {status}</div>
<div class="headline">{title}</div>
<div class="labels"><span>Original answer <strong>{answer}</strong></span>
<span>Archive tag <strong>{tag}</strong></span></div></li>"""


def _proposal(rule, number):
    key = _text(rule["id"])
    examples = "".join(_example(e) for e in rule["examples"])
    examples = f"<ul>{examples}</ul>" if examples else "<p>No example headlines supplied.</p>"
    actions = "".join(
        f'<label><input type="radio" name="decision-{number}" value="{action}"'
        f'{" checked" if action == "pending" else ""}>{action.title()}</label>'
        for action in ACTIONS
    )
    return f"""<article id="proposal-{number}" aria-labelledby="heading-{number}" tabindex="-1">
<h2 id="heading-{number}"><span class="code">{key}</span>{_text(rule["proposal"])}</h2>
<table><caption>Evidence for {key}</caption>
<thead><tr><th scope="col">Period</th><th scope="col">Cases</th><th scope="col">Fixes</th>
<th scope="col">Losses</th><th scope="col">Net</th></tr></thead>
<tbody>{_evidence("Discovery", rule["discovery"])}{_evidence("Validation", rule["validation"])}</tbody></table>
<h3>Example headlines</h3>{examples}
<fieldset disabled>
<legend>Your decision for {key}</legend>
<div class="actions">{actions}</div>
<label class="note">Note for {key} <span>Optional · 500 characters max</span>
<textarea rows="2" maxlength="500" spellcheck="false"></textarea></label>
</fieldset>
<a class="return" href="#draft">Back to draft summary ↑</a>
</article>"""


def write_review(path: Path, packet: dict) -> Path:
    """Create one new HTML file. Only discovery and validation evidence enter the draft."""
    path = Path(path)
    study, rules = packet["study"], packet["rules"]
    if not isinstance(study, str) or not re.fullmatch(r"[a-fA-F0-9]+", study):
        raise ValueError("Expected a hexadecimal study digest")
    ids = [_text(rule["id"]) for rule in rules]
    if len(ids) != len(set(ids)) or any("\n" in key or "\r" in key for key in ids):
        raise ValueError("Each proposal needs a unique single-line ID")
    cards = "".join(_proposal(rule, i) for i, rule in enumerate(rules, 1))
    if not cards:
        cards = '<article><h2>No proposals in this packet</h2><p>You can download an empty decision list.</p></article>'
    css = Path(__file__).with_suffix(".css").read_text(encoding="utf8")
    script = Path(__file__).with_suffix(".js").read_text(encoding="utf8")
    page = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
 script-src 'sha256-{_hash(script)}'; style-src 'sha256-{_hash(css)}'">
<title>Editorial rule review · JJM</title>
<style>{css}</style></head>
<body>
<header><strong>JJM</strong><span>Editorial review</span><small>Offline preview</small></header>
<main>
<h1>Which rules would you try?</h1>
<p class="intro">Consider each proposal for a separate offline evaluation. Every decision starts pending.
<b>Nothing here activates a rule.</b> Only discovery and validation evidence is shown.</p>
<noscript>Enable JavaScript to record decisions and download a draft. You can still read the evidence.</noscript>
<div class="layout">
<aside id="draft" tabindex="-1" aria-labelledby="summary">
<h2 id="summary">Your draft</h2>
<p id="counts" role="status" aria-atomic="true">{len(rules)} pending</p>
<a id="next" hidden>Go to first pending proposal ↓</a>
<button type="button" id="download" disabled>Download decisions.json</button>
<p>The file includes all decisions and notes, even for pending proposals.
Download before leaving or reloading. Changes stay in this tab until you download.</p>
<details><summary>Study digest</summary><code id="study">{study}</code></details>
</aside>
<div>
<p class="guide"><b>Read the evidence.</b> Cases count stories that met the rule.
A fix turns a miss into an archive tag match. A loss does the reverse. Net is fixes minus losses.
Check the original matches for counterexamples. A miss alone does not mean the rule would help.</p>
<form id="proposals" autocomplete="off" aria-label="Proposed rules">{cards}</form>
</div></div>
</main>
<footer>Example headlines by English Wikinews contributors via MegaRhyme · CC BY 2.5<br>
https://www.megarhyme.com/blog/wikinews-dataset/ · https://creativecommons.org/licenses/by/2.5/</footer>
<script>{script}</script></body></html>
"""
    with path.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(page)
    return path
