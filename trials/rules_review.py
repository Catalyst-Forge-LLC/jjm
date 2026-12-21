"""Build a self-contained editorial review draft from an offline proposal packet."""
from __future__ import annotations

from html import escape
from math import isfinite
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


def _words(items):
    if not isinstance(items, list):
        raise ValueError("Expected a list of words")
    return [_text(item) for item in items]


def _vocabulary(sections):
    if not sections:
        return ""
    lists = []
    for name, words in sections.items():
        items = "".join(f"<li>{word}</li>" for word in _words(words))
        content = f"<ol>{items}</ol>" if items else "<p>No words qualified.</p>"
        lists.append(f"<details><summary>{_text(name)} ({len(words)})</summary>{content}</details>")
    return f"""<section class="vocabulary" aria-labelledby="words">
<h2 id="words">Section word lists</h2>
<p>Words seen in at least five training articles, at least 70% in that section.
Title and lead count once together. The lead is the first eligible paragraph.</p>
{''.join(lists)}</section>"""


def _example(example):
    title, answer, tag, period = (_text(example[k]) for k in ("title", "choice", "tag", "period"))
    status = ('<b class="match">Original match</b>' if answer == tag
              else '<b class="miss">Original miss</b>')
    lead = f'<p class="lead"><b>Lead</b> {_text(example["lead"])}</p>' if example.get("lead") else ""
    labels = [("Original answer", answer), ("Archive tag", tag)]
    if example.get("runner"):
        labels.append(("Runner-up", _text(example["runner"])))
    if "gap" in example:
        gap = example["gap"]
        if type(gap) not in (int, float) or not isfinite(gap) or gap < 0:
            raise ValueError("Invalid score gap")
        labels.append(("Top two score gap", gap))
    if "cues" in example:
        labels.append(("Matched words", ", ".join(_words(example["cues"])) or "None"))
    info = "".join(f"<span>{label} <strong>{value}</strong></span>" for label, value in labels)
    return f"""<li><div class="meta">{period} · {status}</div>
<div class="headline">{title}</div>{lead}
<div class="labels">{info}</div></li>"""


def _summary(rule, key):
    if "evidence_note" in rule:
        return f'<p>{_text(rule["evidence_note"])}</p>'
    return f"""<table><caption>Evidence for {key}</caption>
<thead><tr><th scope="col">Period</th><th scope="col">Cases</th><th scope="col">Fixes</th>
<th scope="col">Losses</th><th scope="col">Net</th></tr></thead>
<tbody>{_evidence("Discovery", rule["discovery"])}{_evidence("Validation", rule["validation"])}</tbody></table>"""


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
{_summary(rule, key)}
<h3>Examples</h3>{examples}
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
    model = f'<p>Original classifier <strong>{_text(packet["model"])}</strong></p>' if "model" in packet else ""
    cards = "".join(_proposal(rule, i) for i, rule in enumerate(rules, 1))
    if not cards:
        cards = '<article><h2>No proposals in this packet</h2><p>You can download an empty decision list.</p></article>'
    css = Path(__file__).with_suffix(".css").read_text(encoding="utf8")
    script = Path(__file__).with_suffix(".js").read_text(encoding="utf8")
    guide = _text(packet.get("guide", "Cases count stories that met the rule. "
                  "A fix turns a miss into an archive tag match. A loss does the reverse. Net is fixes minus losses. "
                  "Check the original matches for counterexamples. A miss alone does not mean the rule would help."))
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
{model}
<p class="guide">{guide}</p>
{_vocabulary(packet.get("vocabulary"))}
<form id="proposals" autocomplete="off" aria-label="Proposed rules">{cards}</form>
</div></div>
</main>
<footer>Headlines and any shortened leads by English Wikinews contributors via MegaRhyme · CC BY 2.5<br>
https://www.megarhyme.com/blog/wikinews-dataset/ · https://creativecommons.org/licenses/by/2.5/</footer>
<script>{script}</script></body></html>
"""
    with path.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(page)
    return path
