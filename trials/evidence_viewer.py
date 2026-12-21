"""Local inspection of passage choices and errors. The HTML contains article text."""
from __future__ import annotations

import argparse
from collections import Counter
from html import escape
import json
from pathlib import Path

from trials.desk_calculator import _hash
from trials.desk_scores import queue
from trials.evidence_audit import audit
from trials.evidence_data import BUDGET, RESULTS, passages, split
from trials.news_timing import OPTIONS

STYLE = """
:root {color:#16343b;background:#f8f7f2;font:16px/1.55 system-ui,sans-serif}
body {max-width:990px;margin:0 auto;padding:1.8rem 4vw}
header {display:flex;justify-content:space-between;border-top:4px solid;padding:.8rem 0}
header b {font: bold 1.5rem Georgia,serif}
h1 {font: bold clamp(2rem,5vw,3.1rem)/1.1 Georgia,serif;letter-spacing:-.025em;margin:.8em 0 .3em}
p {margin:.5rem 0 1rem}
.intro {max-width:74ch;color:#43585a}
form {display:flex;align-items:end;gap:1rem;flex-wrap:wrap;margin:1.7rem 0 1rem}
label {flex:1 1 220px;font-weight:650}
select,input {font:inherit;background:white;color:inherit;border:1px solid #909e99;padding:.6rem;border-radius:.4rem;
  width:100%;display:block;box-sizing:border-box;margin:.2rem 0}
details {border:1px solid #d0d9d5;border-radius:.65rem;margin:.7rem 0;background:white;overflow-wrap:anywhere}
summary {cursor:pointer;font-weight:650;padding:1.15rem}
summary span {color:#415a5f;font-weight:500}
summary:focus-visible, select:focus-visible, input:focus-visible {outline:3px solid #007d76;outline-offset:-3px}
.inside {padding:0 1.15rem 1rem}
.meta,footer,small {color:#425e64;font-size:.9rem}
.tag {border-radius:.27rem;padding:.22rem .42rem;font-size:.8rem;background:#edf1f1;font-weight:650;display:inline-block}
.gain {color:#075941;background:#dbf5e9}
.loss {color:#8e3617;background:#ffebe2}
.grid {display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:.55rem;margin-bottom:.9rem}
.grid div {padding:.7rem;background:#f2f6f5;border-radius:.45rem}
.grid strong,small {display:block}
.passage {border-left:4px solid #d6dfdd;padding:.5rem 1rem;margin:.65rem 0}
.passage p {font-family:Georgia,serif;font-size:1.07rem;margin:.35rem 0}
.pick {border-color:#077268;background:#eef8f6}
footer {padding-top:1.4rem;overflow-wrap:anywhere}
"""
SCRIPT = """
const stories = Array.from(document.querySelectorAll('details'));
const field = document.getElementById('find'), filter = document.getElementById('filter');
function show() {
  const q = field.value.trim().toLowerCase();
  const items = stories.filter(d => {
    d.hidden = !(d.classList.contains(filter.value) && d.querySelector('summary').textContent.toLowerCase().includes(q));
    return !d.hidden;
  });
  document.getElementById('total').textContent = items.length + ' of ' + stories.length + ' stories';
}
field.oninput = filter.onchange = show;
document.querySelector('form').onsubmit = e => e.preventDefault();
show();
"""


def card(article, candidates, results, rank):
    uid, day, title, tag = article
    trial, full = results["A"], results["P"]
    lead = results["L"]
    opened = bool(trial.line)
    if [num for num, _ in candidates] != sorted({num for num, _ in candidates}) or len(candidates) != len(full.gaps):
        raise ValueError("Cannot align source lines with the measured decision")
    if trial.line and trial.line != full.line:
        raise ValueError("Selective and full ranking disagree")
    tags = ["all", "opened" if opened else "skipped", "correct" if trial.choice == tag else "wrong"]
    effect, style = "Same decision", ""
    if trial.choice != lead.choice:
        if trial.choice == tag:
            effect, style = "Gained a match", "gain"
        elif lead.choice == tag:
            effect, style = "Lost a match", "loss"
        else:
            effect = "Both missed"
        tags.append("changed")
        if style:
            tags.append(style)
    if trial.choice != tag and rank > BUDGET:
        tags.append("escaped")
    if opened and trial.line != lead.line:
        tags.append("different")
    summary = (f'<span>#{uid} · </span>{escape(title)} '
               f'<span class="tag {style}">{effect}</span>')
    tiles = []
    for m, name in (("T", "Title only"), ("L", "Always lead"), ("A", "Selective passage"), ("R", "Routed")):
        r = results[m]
        source = f"Line {r.line}" if r.line else "Title only"
        model = "JEV" if r.calls else "Small model"
        tiles.append(f'<div><small>{name}</small><strong>{OPTIONS[r.choice]}</strong>'
                     f'<small>{model} · {source}</small></div>')
    status = "in the review queue" if rank <= BUDGET else "outside review"
    if opened:
        action = f"JJM opened this story and sent line {trial.line} with the title."
    else:
        action = ("JJM kept this story closed. The passage scores below come from the separate run "
                  "that opened every story.")
    blocks = []
    for (line, text), gap in zip(candidates, full.gaps, strict=True):
        chosen = line == full.line
        flags = ["Lead"] if line == lead.line else []
        if chosen:
            flags.append("Selected" if opened else "Would select")
        note = " · ".join([f"Line {line}", f"Difference {gap:.4f}"] + flags)
        blocks.append(f'<div class="passage{" pick" if chosen else ""}"><small>{note}</small>'
                      f'<p>{escape(text)}</p></div>')
    counts = Counter(tags)
    return counts, f"""<details class="{' '.join(tags)}" id="story-{uid}">
<summary>{summary}</summary>
<div class="inside">
<p class="meta">{day.isoformat()} · Archive tag <b>{OPTIONS[tag]}</b> · Selective review rank {rank}, {status}</p>
<div class="grid">{''.join(tiles)}</div>
<p>The small model favored <b>{OPTIONS[trial.first]}</b> ({trial.primary:.4f}) over
<b>{OPTIONS[trial.second]}</b>. {action}</p>
{''.join(blocks)}
</div></details>"""


def write_viewer(path, entries):
    counts = Counter()
    cards = []
    for flags, markup in entries:
        counts.update(flags)
        cards.append(markup)
    choices = [("all", "All stories"), ("gain", "Gained a match"), ("loss", "Lost a match"),
               ("changed", "Changed decision"), ("different", "Selected a later passage"),
               ("skipped", "Kept closed"), ("wrong", "Missed the tag"), ("escaped", "Missed outside review")]
    filters = "".join(f'<option value="{k}">{v} ({counts[k]})</option>' for k, v in choices)
    page = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
  script-src 'sha256-{_hash(SCRIPT)}'; style-src 'sha256-{_hash(STYLE)}'">
<title>What did JJM read?</title><style>{STYLE}</style></head>
<body>
<header><b>JJM</b><span>Wikinews · 2013–14</span></header>
<main>
<h1>What did JJM read?</h1>
<p class="intro">Inspect the first run, one story at a time. Gains and losses compare the selective passage
with always sending the lead to JEV. A match means the answer agrees with the archive’s section tag.</p>
<p class="intro">JJM opens a story when the small model’s top title weight falls below 0.70.
It chooses the passage with the largest difference between the scores for the two leading sections.
Either section can win. A large gap can still point to a misleading passage.</p>
<form><label>Show<select id="filter">{filters}</select></label>
<label>Find a headline or row<input id="find" type="search" autocomplete="off"></label></form>
<p role="status" id="total"></p>
{''.join(cards)}
</main>
<footer>Source titles and shortened passages by English Wikinews contributors. Extracted, filtered and
ranked locally from the MegaRhyme archive. Source line numbers refer to the archived article text.
<a href="https://www.megarhyme.com/blog/wikinews-dataset/" rel="noreferrer">Dataset</a> ·
<a href="https://creativecommons.org/licenses/by/2.5/" rel="noreferrer">CC BY 2.5</a></footer>
<script>{SCRIPT}</script>
</body></html>
"""
    with path.open("x", encoding="utf8", newline="\n") as target:
        target.write(page)


def build(archive, path):
    manifest, _, test, raw = split(archive)
    _, runs = audit(json.loads(RESULTS.read_bytes()), manifest)
    ranks = {uid: pos for pos, uid in enumerate(queue(runs["A"][0]), 1)}
    entries = []
    for row in test:
        uid = row[0]
        results = {m: batches[0][uid] for m, batches in runs.items()}
        entries.append(card(row, passages(raw[uid-1]["text"]), results, ranks[uid]))
    write_viewer(path, entries)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    build(args.archive, args.out)
