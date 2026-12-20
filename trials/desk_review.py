"""Build a self-contained, blind review exercise. No labels, predictions, or session data."""
from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

from trials.news_timing import OPTIONS

HERE = Path(__file__).parent


def _hash(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()


def write_review(path: Path, items: list[dict], manifest_digest: str) -> Path:
    """Write one new offline HTML file. The caller owns the records, order and manifest."""
    path = Path(path)
    if path.suffix.lower() != ".html" or not isinstance(manifest_digest, str) or not manifest_digest.strip():
        raise ValueError("Supply an HTML filename and a manifest digest.")
    if not items:
        raise ValueError("Supply at least one headline.")
    ids = set()
    for item in items:
        if (not isinstance(item, dict) or set(item) != {"id", "title", "lead"}
                or type(item["id"]) is not int or not 0 < item["id"] < 2**53 or item["id"] in ids
                or not isinstance(item["title"], str) or not item["title"].strip()
                or not isinstance(item["lead"], str)):
            raise ValueError("Use only a unique positive integer id, a title and a lead for each story.")
        ids.add(item["id"])

    data = json.dumps(dict(manifest_digest=manifest_digest, items=items, options=OPTIONS),
                      ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    script = (HERE / "desk_review.js").read_text(encoding="utf8")
    css = (HERE / "desk_review.css").read_text(encoding="utf8")
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none';
  script-src 'sha256-{_hash(script)}'; style-src 'sha256-{_hash(css)}'">
<title>Headline review · JJM News Desk</title>
<style>{css}</style>
</head>
<body>
<header><strong>JJM</strong><span>News desk</span><small>Offline</small></header>
<main>
  <div class="line"><span id="phase">First pass</span><span id="count"></span></div>
  <progress id="progress" value="0" max="{len(items)}" aria-label="Items submitted"></progress>
  <noscript>Enable JavaScript locally to use the timer. This page makes no network requests.</noscript>
  <section id="rest">
    <h1 id="heading" tabindex="-1">Which section fits?</h1>
    <p id="instructions">Read one headline at a time. Choose a section to record your answer, or defer if
    you’re unsure. Open the article lead when you need more context.</p>
    <p id="details">Timing starts when you open a headline and stops when you choose. Switching tabs pauses
    the clock and counts as an interruption. Take breaks between headlines.</p>
    <div class="actions">
      <button id="next" class="primary" disabled>Start first headline</button>
      <button id="load" disabled>Resume from JSON</button>
      <input id="file" type="file" accept=".json,application/json" hidden>
      <button id="download" hidden>Download JSON</button>
    </div>
    <p class="note">Answers stay in this tab. Download your progress between headlines before closing or
    reloading. To continue later, reopen this file and choose <b>Resume from JSON</b>.</p>
    <p id="message" role="status"></p>
  </section>
  <section id="story" hidden>
    <div class="line">
      <span id="index"></span>
      <span><span id="clock" role="timer" aria-label="Active time"></span>
      <button id="pause" class="link">Pause</button></span>
    </div>
    <h1 id="title" tabindex="-1"></h1>
    <button id="reveal" class="link" aria-controls="lead">Read article lead</button>
    <p id="lead" tabindex="-1" hidden></p>
    <p id="previous" hidden></p>
    <fieldset><legend>Choose one to finish this headline</legend><div id="choices"></div></fieldset>
  </section>
  <section id="paused" hidden>
    <h1>Timing paused</h1>
    <p id="breaks"></p>
    <button id="resume" class="primary">Resume headline</button>
  </section>
</main>
<footer>
  <span>Wikinews contributors via MegaRhyme · CC BY 2.5</span>
  <details><summary>Source and license</summary>
    Headlines and shortened article extracts from the Wikinews dataset.<br>
    https://www.megarhyme.com/blog/wikinews-dataset/<br>
    https://creativecommons.org/licenses/by/2.5/
  </details>
</footer>
<script type="application/json" id="exercise">{data}</script>
<script>{script}</script>
</body></html>
"""
    with path.open("x", encoding="utf8", newline="\n") as out:
        out.write(page)
    return path
