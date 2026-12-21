"""Local inspection of the initial verification grid. The generated file contains article text."""
from __future__ import annotations

from collections import Counter
from datetime import date
from hashlib import sha256
from html import escape
from pathlib import Path

from trials.desk_calculator import _hash
from trials.evidence_viewer import SCRIPT as FILTER_SCRIPT, STYLE as VIEWER_STYLE
from trials.verify_audit import check_row
from trials.verify_data import OPTIONS, fingerprint, passages
from trials.verify_grid import BUDGET
from trials.verify_policy import METHODS, choice, gap

FILTERS = {
    "all": "All stories", "reread": "G reread a passage", "gain": "G fixed a miss",
    "loss": "G lost a match", "switch": "G changed one miss to another",
    "same": "G reread without changing", "different": "G and C chose different inputs",
    "disagree": "G and C gave different answers", "miss": "G missed the tag",
    "escaped": "G missed outside the risk queue cutoff", "opportunity": "Another passage matched when G missed",
}
STYLE = VIEWER_STYLE + """
label {min-width:0}
.grid {grid-template-columns:repeat(3,minmax(0,1fr))}
.grid .main {background:#e0f2ed}
.passage {padding-block:.75rem}
.passage p {margin-block:.6rem}
h2 {font-size:1.05rem;margin:1.25rem 0 .45rem}
@media(max-width:620px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:375px){.grid{grid-template-columns:1fr}}
"""
SCRIPT = FILTER_SCRIPT + """
function openStory() {
  const item = document.getElementById(location.hash.slice(1));
  if (!item || !stories.includes(item)) return;
  if (item.hidden) { filter.value = 'all'; field.value = ''; show(); }
  item.open = true;
  item.scrollIntoView();
}
window.addEventListener('hashchange', openStory);
openStory();
"""


def _effect(before, after, tag):
    if before == after:
        return "same", "Same answer"
    if after == tag:
        return "gain", "Fixed a miss"
    if before == tag:
        return "loss", "Lost a match"
    return "switch", "Changed to another miss"


def _score(value, low=0):
    if type(value) not in (float, int) or not low <= value <= 1:
        raise ValueError("Invalid selection or review score")
    return value


def _card(entry, source, rows, paths, ranks):
    uid, tag, day, title_hash, expected = entry
    title = source["title"].strip()
    candidates = dict(passages(source["text"]))
    if (tag not in OPTIONS or date.fromisoformat(source.get("date", day)) != date.fromisoformat(day)
            or sha256(title.encode()).hexdigest() != title_hash
            or [[line, fingerprint(text)] for line, text in candidates.items()] != expected):
        raise ValueError(f"Source changed for article {uid}")
    if set(rows) != {0, *candidates}:
        raise ValueError(f"Missing or unexpected grid lines for article {uid}")
    weights = {line: check_row(row, uid, line)[2] for line, row in rows.items()}
    answers = {line: choice(w) for line, w in weights.items()}
    selected = {k: paths[k]["selected"][uid] for k in METHODS}
    if selected["T"] != 0 or any(type(line) is not int or line not in answers for line in selected.values()):
        raise ValueError(f"Invalid selected evidence for article {uid}")
    scores = {}
    for k in ("G", "C"):
        by_line = paths[k]["scores"].get(uid, {})
        if set(by_line) != set(candidates):
            raise ValueError(f"Missing candidate scores for article {uid}")
        scores[k] = {line: _score(v, -1 if k == "G" else 0) for line, v in by_line.items()}
        if selected[k] and selected[k] != min(candidates, key=lambda line: (-scores[k][line], line)):
            raise ValueError(f"Selected line does not follow {k} scores for article {uid}")

    g, c = selected["G"], selected["C"]
    style, effect = _effect(answers[0], answers[g], tag) if g else ("", "Kept title")
    flags = ["all"]
    if g:
        flags.extend(["reread", style])
    if g != c:
        flags.append("different")
    if answers[g] != answers[c]:
        flags.append("disagree")
    if answers[g] != tag:
        flags.append("miss")
        if ranks["risk"][uid] > BUDGET:
            flags.append("escaped")
        if any(answers[line] == tag for line in candidates):
            flags.append("opportunity")

    tiles = []
    for k in "TGCAMD":
        line = selected[k]
        answer = answers[line]
        if "choices" in paths[k] and paths[k]["choices"][uid] != answer:
            raise ValueError(f"Policy result differs from grid for article {uid}")
        evidence = f"Line {line}" if line else "Title only"
        match = "Match" if answer == tag else "Miss"
        tiles.append(f'<div class="{"main" if k in "GC" else ""}"><small>{k} · {METHODS[k]}</small>'
                     f'<strong>{OPTIONS[answer]}</strong><small>{evidence} · {match}</small></div>')

    risk = _score(paths["G"]["risks"][uid])
    queue = " · ".join(f"{q.title()} #{order[uid]}" for q, order in ranks.items())
    status = "Inside" if ranks["risk"][uid] <= BUDGET else "Outside"
    blocks = []
    for line, text in candidates.items():
        picked = [k for k in ("G", "C") if selected[k] == line]
        note = "Selected by " + " and ".join(picked) if picked else "Neither G nor C chose this line"
        result, change = _effect(answers[0], answers[line], tag)
        match = "Match" if answers[line] == tag else "Miss"
        blocks.append(f"""<div class="passage{' pick' if picked else ''}">
<small><b>Line {line} · {note}</b></small>
<p>{escape(text)}</p>
<small>G net gain {scores['G'][line]:+.3f} · C change {scores['C'][line]:.3f}</small>
<strong>{OPTIONS[answers[line]]}</strong> · {match} <span class="tag {result}">{change}</span>
<small>JEV top weight {max(weights[line]):.3f} · Gap {gap(weights[line]):.3f}</small>
</div>""")
    markup = f"""<details id="story-{uid}" class="{' '.join(flags)}">
<summary><span>#{uid} · </span>{escape(title)} <span class="tag {style}">G · {effect}</span></summary>
<div class="inside">
<p class="meta">{escape(day)} · Archive tag <strong>{OPTIONS[tag]}</strong> ·
Title-only JEV top weight {max(weights[0]):.3f} · Gap {gap(weights[0]):.3f}</p>
<div class="grid">{''.join(tiles)}</div>
<h2>Would a person see G’s answer?</h2>
<p>{status} the first {BUDGET} risk reviews · Estimated error risk {risk:.3f}<br><small>{queue}</small></p>
<h2>What JEV answered with the title and each passage</h2>
{''.join(blocks) if blocks else '<p>No eligible passages. All methods used the title alone.</p>'}
</div></details>"""
    # Lead with changes under G, then unchanged G rereads, then alternative opportunities.
    priority = {"gain": 0, "loss": 1, "switch": 2, "same": 3}.get(style, 4 if "opportunity" in flags else 5)
    return (priority, uid), flags, markup


def write_cases(path: Path, raw, manifest, grid, paths) -> Path:
    """Render a new local file from audited, in-memory decisions and their matching archive."""
    path = Path(path)
    entries = manifest["test"]
    ids = {r[0] for r in entries}
    if (not ids or len(ids) != len(entries) or ids != grid.keys()
            or any(type(i) is not int or not 1 <= i <= len(raw) for i in ids)
            or any(paths[k]["selected"].keys() != ids for k in METHODS)):
        raise ValueError("Test articles and policy decisions must match")
    ranks = {}
    for key in ("risk", "gap", "value", "mixed"):
        order = paths["G"]["ranking"][key]
        if set(order) != ids or len(order) != len(ids):
            raise ValueError("Incomplete review queue")
        ranks[key] = {uid: rank for rank, uid in enumerate(order, 1)}
    cards = sorted(_card(entry, raw[entry[0]-1], grid[entry[0]], paths, ranks) for entry in entries)
    counts = Counter(flag for _, flags, _ in cards for flag in flags)
    filters = "".join(f'<option value="{key}">{name} ({counts[key]})</option>' for key, name in FILTERS.items())
    html = f"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
 script-src 'sha256-{_hash(SCRIPT)}'; style-src 'sha256-{_hash(STYLE)}'">
<title>Which passage changed the answer? · JJM</title><style>{STYLE}</style></head>
<body>
<header><b>JJM</b><span>Verification study · Local copy</span></header>
<main>
<h1>Which passage changed the answer?</h1>
<p class="intro"><b>G</b> predicts net gain, the chance of fixing an error minus the chance of losing a match.
<b>C</b> predicts any change, including a switch between two wrong answers.
Each ranks the best passage per story and requests a second answer for up to {BUDGET} stories across the batch.
The scores use models fitted on an earlier sample. They estimate what might happen before JEV sees a passage.</p>
<p class="intro">Compare G with the title-only answer. A match means agreement with the Wikinews tag.
Each passage below was tested separately with its title in the initial experiment. Unchosen results show
alternatives the policy could not see. The gap is the difference between JEV’s two largest weights.</p>
<form><label>Show<select id="filter">{filters}</select></label>
<label>Find a headline or archive row<input id="find" type="search" autocomplete="off"></label></form>
<p id="total" role="status"></p>
{''.join(card for _, _, card in cards)}
</main>
<footer>Local inspection only. This file includes headlines and shortened passages by English Wikinews
contributors, filtered and ranked from the MegaRhyme archive. Line numbers refer to the archived text.
Dataset https://www.megarhyme.com/blog/wikinews-dataset/ · CC BY 2.5 https://creativecommons.org/licenses/by/2.5/</footer>
<script>{SCRIPT}</script></body></html>
"""
    with path.open("x", encoding="utf8", newline="\n") as stream:
        stream.write(html)
    return path
