"""Read-only, local history of simulated requests. Never publish the embedded headlines."""
from __future__ import annotations

from datetime import datetime, timezone
from html import escape
from pathlib import Path
from typing import NamedTuple

from trials.desk_calculator import _hash
from trials.feedback_cases import STYLE
from trials.feedback_features import word_digest, words
from trials.feedback_learn import Rule
from trials.feedback_stream import WIDTH
from trials.news_timing import OPTIONS

PERIODS = {"june": "June 2014", "repeat": "July–August 2014 replay"}
ARMS = {
    "wait": ("Wait", "Ask on the first later match. Assume every request is accepted."),
    "case": ("Case", "Show earlier evidence for each matching headline with current support. "
             "Check it once, using the ordinary queue when possible. Matching drafts stay inactive."),
    "selective": ("Selective", "Accept only if earlier support still qualifies and the proposed "
                   "section ranks second on this headline. Discard declined drafts."),
}


class Story(NamedTuple):
    uid: int
    title: str
    tag: str
    block: int
    stamp: int

    def heading(self):
        time = datetime.fromtimestamp(self.stamp / 1000, timezone.utc)
        return (f"<small>Block {self.block} · {time:%Y-%m-%d %H:%M:%S} UTC · #{self.uid}</small>"
                f"<b>{escape(self.title)}</b>")


def _index(stream):
    rows = {}
    previous = None
    for i, (uid, title, tag, _, stamp) in enumerate(stream):
        if (type(uid) is not int or uid in rows or tag not in OPTIONS or type(stamp) is not int
                or previous is not None and (stamp, uid) < previous):
            raise ValueError("Invalid or unordered story stream")
        previous = stamp, uid
        rows[uid] = Story(uid, title, tag, i // WIDTH + 1, stamp)
    return rows


def _examples(ids, rows):
    if not ids:
        return "<p>None observed.</p>"
    ordered = sorted((rows[i] for i in ids), key=lambda row: (row.stamp, row.uid))
    return "<ol>" + "".join(f"<li>{row.heading()}</li>" for row in ordered) + "</ol>"


def _evidence(event, row, rows):
    """Describe the request only from its trigger and released observations."""
    rule = Rule(*event["rule"])
    decoder = {word_digest(w): w for w in words(row.title)}
    draft, lag, triggers = (event[k] for k in ("drafted", "lag", "triggers"))
    fixes, losses = event["fixes"], event["losses"]
    prior = fixes + losses
    if (any(type(n) is not int for n in (draft, lag, triggers, event["block"]))
            or not 0 < draft < row.block or event["block"] != row.block or lag != row.block - draft
            or triggers < len(prior) or len(set(prior)) != len(prior)
            or any(type(i) is not int or i not in rows or rows[i].block >= row.block for i in prior)
            or rule.source != event["original"] or rule.kind == "word" and rule.token not in decoder):
        raise ValueError("Request does not match the trigger or earlier evidence")
    return f"""<h3>What was known when JJM asked</h3>
<p>Original choice <b>{OPTIONS[rule.source]}</b> · Drafted after block {draft} ·
Waited {lag} {'block' if lag == 1 else 'blocks'}</p>
<p><b>Candidate rule</b> · {escape(rule.describe(decoder))}</p>
<p>Earlier matches {triggers} · Supporting edits {len(fixes)} · Contrary examples {len(losses)}</p>
<h3>Observed edits to {OPTIONS[rule.target]}</h3>{_examples(fixes, rows)}
<h3>Observed confirmations of {OPTIONS[rule.source]}</h3>{_examples(losses, rows)}"""


def _outcome(event, row, case):
    accepted, queued = event["accepted"], event["queued"]
    retired, impact = event["retired"], event["impact"]
    original, answer, after = (event[k] for k in ("original", "answer", "after"))
    if (type(queued) is not bool or (accepted is None) != case or not case and type(accepted) is not bool
            or case and answer != original or not (case or queued) and after != answer
            or retired is not None and (not accepted or type(retired) is not int or retired < row.block)):
        raise ValueError("Inconsistent decision or check")
    if case:
        decision = "One case only · No rule activated"
        check = "Ordinary check, already queued" if queued else "Additional check"
    else:
        decision = "Rule accepted" if accepted else "Rule declined"
        check = "Ordinary check" if queued else "No check"
    if answer == original:
        result = "Original choice kept"
    elif answer == row.tag:
        result = "Fixed a miss"
    elif original == row.tag:
        result = "Lost a match" if queued else "Unreviewed harm"
    else:
        result = "Changed one miss to another"
    if after != answer:
        check += " · Corrected a miss" if after == row.tag else " · Spoiled a match"
    residual = after != row.tag
    status = ("Unreviewed miss" if residual and not (queued or case) else
              "Miss after check" if residual else "Matches archive")
    kind = "loss" if residual else "gain"
    lifecycle = "<p>Lifetime counts unavailable.</p>" if accepted else ""
    if impact is not None:
        changed, fixes, harms = impact
        if (case or any(type(n) is not int or n < 0 for n in impact)
                or fixes + harms > changed or not accepted and changed):
            raise ValueError("Invalid lifetime counts")
        if accepted:
            lifecycle = (f"<p>Changed decisions {changed} · Fixes {fixes} · Harms {harms} · "
                         f"Other misses {changed - fixes - harms}</p>")
    if accepted:
        stop = f"Retired after block {retired}" if retired is not None else "Active at the end"
        lifecycle = f"<h3>Rule lifetime · {stop}</h3>{lifecycle}"
    return f"""<details><summary>Reveal simulated outcome and archive comparison</summary>
<div class="inside"><p><b>{decision}</b> · {check}</p>
<p>Before review {OPTIONS[original]} → {OPTIONS[answer]} · {result}</p>
<p>Before later repair {OPTIONS[after]} · Archive {OPTIONS[row.tag]} ·
<span class="tag {kind}">{status}</span></p>{lifecycle}</div></details>"""


def _history(key, period, arm, events, rows):
    case = arm == "case"
    title, description = ARMS[arm]
    cards = []
    item = "Match" if case else "Request"
    for index, event in enumerate(events, 1):
        uid = event["uid"]
        if type(uid) is not int or uid not in rows:
            raise ValueError("Unknown request headline")
        row = rows[uid]
        evidence = _evidence(event, row, rows)
        outcome = _outcome(event, row, case)
        cards.append(f"""<details><summary><span class="tag">{item} {index}</span>{row.heading()}</summary>
<div class="inside">{evidence}{outcome}</div></details>""")
    if case:
        if len({e["uid"] for e in events}) != len(events):
            raise ValueError("Only one case check per headline")
        queued = sum(e["queued"] for e in events)
        extra = len(events) - queued
        totals = (f"Matches {len(events)} · Already queued {queued} · Additional checks {extra} · "
                  f"Extra inspection time {15*extra} s")
    else:
        accepted = sum(e["accepted"] for e in events)
        retired = sum(e["retired"] is not None for e in events)
        totals = (f"Requests {len(events)} · Accepted {accepted} · Declined {len(events)-accepted} · Withdrawn {retired} · "
                  f"Decision and withdrawal time {60*len(events)+30*retired} s")
    return f"""<section id="{key}"><h2>{period} · {title}</h2>
<p>{description}</p><p class="meta">{totals}</p>
{''.join(cards) or '<p>No requests in this history.</p>'}
<a href="#top">Back to histories ↑</a></section>"""


def write_cases(path: Path, sources, examples) -> Path:
    """Create a standalone local HTML file. Take each request's support from its own snapshot."""
    path = Path(path)
    links, sections = [], []
    for period, label in PERIODS.items():
        rows = _index(sources[period])
        for arm, (title, _) in ARMS.items():
            key = f"{period}-{arm}"
            events = examples[period][arm]
            links.append(f'<a href="#{key}">{label} · {title} ({len(events)})</a>')
            sections.append(_history(key, label, arm, events, rows))
    html = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
 style-src 'sha256-{_hash(STYLE)}'">
<title>When JJM asked · Local histories</title><style>{STYLE}</style></head>
<body id="top"><header><b>JJM</b><span>Simulated requests · Local copy</span></header>
<main><h1>What did JJM know when it asked?</h1>
<p class="intro">Open a headline to inspect earlier evidence. Reveal the outcome separately.
These are individual simulated histories of JJM routing at 0.70. No editor approved a rule
and no rule was deployed.</p>
<nav aria-label="Jump to a history">{''.join(links)}</nav>
<details><summary>How to read the evidence, outcomes and costs</summary><div class="inside">
<p class="intro">Drafting requires supporting edits on headlines from at least two blocks.
Those edits must cover at least half of earlier matches and outnumber known contrary examples
by at least three to one. Evidence can change between drafting and the next match.</p>
<p class="intro">All decisions in a block of up to {WIDTH} headlines precede its feedback.
Reviewers fix 80% of checked errors and spoil 2% of checked matches in expectation.
A repair can replace an earlier observation after two more full blocks. Prior examples show
the observations available at the request. Their archive tags stay hidden.
Dates show when the headlines appeared.</p>
<p class="intro">Several rules can affect one headline. Conflicting targets keep the original choice.
Lifetime counts include the first match and can overlap. A harm turns a match into a miss
before review. An unreviewed harm also escapes inspection. An observed return to the original
section retires the rule after that block.</p>
<p class="intro">Modeled human time is 60 seconds per rule decision including declines, 30 per
withdrawal, 15 per inspection, 30 per edit and 180 per remaining error to repair.
The subtotals below cover only policy decisions and withdrawals or extra inspections.
An ordinary check is a separate task from a rule decision. Showing prior evidence for an
already queued headline adds no inspection charge.</p>
</div></details>{''.join(sections)}
</main><footer>Local inspection only. Includes headlines from UCI News Aggregator by Fabio Gasparetti ·
CC BY 4.0 · https://creativecommons.org/licenses/by/4.0/</footer>
</body></html>
"""
    with path.open("x", encoding="utf8", newline="\n") as out:
        out.write(html)
    return path
