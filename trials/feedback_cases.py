"""Local, read-only case histories for two seed-zero feedback simulations per classifier."""
from __future__ import annotations

from collections import defaultdict
from html import escape
from pathlib import Path
from typing import NamedTuple

from trials.desk_calculator import _hash
from trials.evidence_viewer import STYLE as VIEWER_STYLE
from trials.feedback_features import word_digest, words
from trials.feedback_learn import POLICIES, Rule
from trials.feedback_stream import MODELS
from trials.news_timing import OPTIONS

SHOW = ("guarded", "eager")
STYLE = VIEWER_STYLE + """
nav {display:flex;flex-wrap:wrap;gap:.5rem;margin:1.3rem 0}
a {color:#086454;text-underline-offset:.2em}
nav a {border:1px solid #b5cdc4;background:white;padding:.45rem .75rem;border-radius:.4rem;font-size:.9rem}
a:focus-visible {outline:3px solid #007d76;outline-offset:3px}
h2 {font:700 1.6rem/1.15 Georgia,serif;margin:2rem 0 .35rem}
h3 {font-size:1rem;margin:1.25rem 0 .45rem}
summary small {margin-top:.5rem}
ol {list-style:none;padding:0}
li {border-left:3px solid #bdd3cc;padding-left:.8rem;margin:.8rem 0}
.inside details {background:#f7faf8}
.inside details ol {padding:0 1rem}
section {scroll-margin-top:1rem}
"""


class Entry(NamedTuple):
    uid: int
    block: int
    original: str
    decision: str
    queued: bool
    after: str
    tag: str
    applied: list
    conflict: bool


def _change(row, through):
    """Latest visible edit at a promotion or withdrawal boundary, never a future tag.

    Both displayed strategies receive repairs. The final partial block cannot promote.
    """
    if row.block + 2 <= through and row.after != row.tag:
        return row.block + 2, "repair", row.after, row.tag
    if row.block <= through and row.queued and row.after != row.decision:
        return row.block, "review", row.decision, row.after
    raise ValueError("No correction available at this boundary")


def _headline(row, titles):
    return f'<small>Block {row.block} · #{row.uid}</small><b>{titles[row.uid]}</b>'


def _observation(row, titles, edit):
    when, channel, before, after = edit
    return (f"{_headline(row, titles)}<small>Model {OPTIONS[row.original]} · "
            f"{channel.title()} after block {when} · {OPTIONS[before]} → {OPTIONS[after]}</small>")


def _effect(row):
    if row.decision == row.tag:
        return "gain", "Fixed a miss"
    if row.original == row.tag:
        return "loss", "Lost a match"
    return "", "Changed one miss to another"


def _impact(row, titles):
    kind, outcome = _effect(row)
    shared = f" · Shared by {len(row.applied)} rules" if len(row.applied) > 1 else ""
    inspection = f"After check {OPTIONS[row.after]}" if row.queued else "Outside review"
    return f"""<li>{_headline(row, titles)}
<small>{OPTIONS[row.original]} → {OPTIONS[row.decision]} · Archive {OPTIONS[row.tag]}{shared}</small>
<span class="tag {kind}">{outcome}</span> {inspection}</li>"""


def _case(rule, event, retired, rows, hits, decoder, titles):
    block, fixes, losses, triggers = (event[k] for k in ("block", "fixes", "losses", "triggers"))
    if (any(type(x) is not int or x < 0 for x in (block, losses, triggers))
            or not fixes or len(set(fixes)) != len(fixes) or len(fixes) + losses > triggers
            or rule.kind == "word" and rule.token not in decoder):
        raise ValueError("Invalid promotion support or missing word")
    observed = []
    supporters = set(fixes)
    if not supporters <= rows.keys():
        raise ValueError("Unknown supporting headline")
    for uid, row in rows.items():
        if uid not in supporters:
            continue
        edit = _change(row, block)
        if row.original != rule.source or row.decision == rule.target or edit[3] != rule.target:
            raise ValueError("Support does not describe this rule")
        observed.append((edit[0], _observation(row, titles, edit)))
    evidence = "".join(f"<li>{item}</li>" for _, item in sorted(observed, key=lambda pair: pair[0]))
    # A mistaken simulated edit can support a rule until a later repair replaces it.
    disputed = [f"#{uid}" for uid in fixes if rows[uid].tag != rule.target]
    hindsight = ("<p>In hindsight, the supporting edit disagreed with the archive on "
                 + ", ".join(disputed) + ".</p>") if disputed else ""

    stop = "Active at the end"
    withdrawal = ""
    if retired:
        end = retired["block"]
        row = rows[retired["uid"]]
        edit = _change(row, end)
        if (row not in hits or edit[:2] != (end, retired["channel"]) or edit[3] != row.original
                or hits[-1].block > end):
            raise ValueError("Withdrawal does not trace to an observed reversal")
        stop = f"Retired after block {end}"
        withdrawal = f"""<h3>What ended the rule</h3>{_observation(row, titles, edit)}
<p>The returned answer restored the model’s original section. Retirement took effect after block {end}.</p>"""
    if hits and hits[0].block <= block:
        raise ValueError("A rule cannot act before the next block")
    gains = sum(r.decision == r.tag for r in hits)
    lost = sum(r.original == r.tag for r in hits)
    counts = f"Later changes {len(hits)} · Fixes {gains} · Losses {lost} · Other misses {len(hits)-gains-lost}"
    impacts = ('<details><summary>Inspect later headlines</summary><ol>'
               + ''.join(_impact(r, titles) for r in hits) + '</ol></details>') if hits else (
                   "<p>No later decision used this rule.</p>")
    return f"""<details>
<summary><span class="tag">Promoted after block {block}</span> {escape(rule.describe(decoder))}
<small>{counts} · {stop}</small></summary>
<div class="inside">
<h3>Evidence when promoted</h3>
<p>Matching headlines so far {triggers} · Supporting edits {len(fixes)} ·
Observed confirmations of the model’s original answer {losses}</p>
<ol>{evidence}</ol>
<h3>Outcomes from block {block+1}</h3>
{hindsight}{impacts}{withdrawal}
</div></details>"""


def _history(model, policy, example, titles, tags, decoder):
    journal = [Entry(*row) for row in example["journal"]]
    blocks = [number for number, b in enumerate(example["blocks"], 1) for _ in range(b["n"])]
    if [row.uid for row in journal] != list(titles) or [row.block for row in journal] != blocks:
        raise ValueError("History does not match the headline stream")
    rows = {r.uid: r for r in journal}
    hits = defaultdict(list)
    for r in journal:
        applied = [Rule(*key) for key in r.applied]
        if (tags[r.uid] != r.tag or r.original not in OPTIONS or r.decision not in OPTIONS or r.after not in OPTIONS
                or not r.queued and r.after != r.decision or bool(applied) != (r.original != r.decision)
                or len(set(applied)) != len(applied) or r.conflict and applied
                or any(rule.source != r.original or rule.target != r.decision for rule in applied)):
            raise ValueError("Cannot align simulated decisions and archive labels")
        for rule in applied:
            hits[rule].append(r)
    promoted, retired = {}, {}
    for event in example["events"]:
        rule = Rule(*event["rule"])
        block = event["block"]
        if event["action"] == "promote" and rule not in promoted and 0 < block < len(example["blocks"]):
            promoted[rule] = event
        elif (event["action"] == "retire" and policy == "guarded" and rule in promoted and rule not in retired
              and type(block) is int and block <= len(example["blocks"])):
            retired[rule] = event
        else:
            raise ValueError("Unexpected rule event")
    if hits.keys() - promoted.keys():
        raise ValueError("Unpromoted rule applied")
    cases = "".join(_case(rule, promoted[rule], retired.get(rule), rows, hits[rule], decoder, titles)
                    for rule in sorted(promoted, key=lambda r: promoted[r]["block"]))
    changed = [r for r in journal if r.applied]
    return f"""<section id="{model}-{policy}">
<h2>{MODELS[model]} · {POLICIES[policy]}</h2>
<p class="meta">Promotions {len(promoted)} · Retirements {len(retired)} · Distinct changes {len(changed)} ·
Fixes {sum(r.decision == r.tag for r in changed)} · Losses {sum(r.original == r.tag for r in changed)} ·
Conflicts {sum(r.conflict for r in journal)}</p>
{cases or '<p>No rules promoted.</p>'}
<a href="#top">Back to histories ↑</a></section>"""


def write_cases(path: Path, stream, traces) -> Path:
    """Create a new local report. Do not publish this file containing source headlines."""
    path = Path(path)
    titles = {uid: escape(title) for uid, title, *_ in stream}
    tags = {uid: label for uid, _, label, *_ in stream}
    if (not titles or len(titles) != len(stream)
            or any(type(uid) is not int or label not in OPTIONS for uid, label in tags.items())):
        raise ValueError("Missing, duplicated or invalid stream IDs or labels")
    decoder = {word_digest(word): word for _, title, *_ in stream for word in words(title)}
    links, sections = [], []
    for model in MODELS:
        for policy in SHOW:
            links.append(f'<a href="#{model}-{policy}">{MODELS[model]} · {POLICIES[policy]}</a>')
            sections.append(_history(model, policy, traces[model][policy], titles, tags, decoder))
    html = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
 style-src 'sha256-{_hash(STYLE)}'">
<title>How rules changed decisions · JJM</title><style>{STYLE}</style></head>
<body id="top"><header><b>JJM</b><span>Simulated feedback · Local copy</span></header>
<main><h1>What happened after a correction?</h1>
<p class="intro">One simulated history per strategy and classifier, using seed 0 throughout.
These are examples from {len(titles):,} headlines. No rules were deployed.</p>
<p class="intro"><b>One correction</b> can promote a rule immediately after a block.
<b>Support and withdrawal</b> requires repeated evidence and retires a rule on the first observed reversal.
Reviews arrive after the current block. Repairs can replace them two blocks later.</p>
<p class="intro">Open a rule to see the evidence available at promotion. Fixes and losses compare the
new decision with the original against the archive tag, before review. Shared changes appear under each
applicable rule but count once per history. Conflicting targets leave the original answer in place.</p>
<nav aria-label="Jump to a history">{''.join(links)}</nav>{''.join(sections)}
</main>
<footer>Local inspection only. Includes headlines from UCI News Aggregator by Fabio Gasparetti · CC BY 4.0 ·
https://creativecommons.org/licenses/by/4.0/</footer>
</body></html>
"""
    with path.open("x", encoding="utf8", newline="\n") as out:
        out.write(html)
    return path
