"""Build a blind offline review or summarize an exported session against the frozen tags."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
from zipfile import BadZipFile

from jjm.contract import MAX_REQUEST_BYTES, parse_json_bytes
from jjm.errors import RequestError
from trials import desk_data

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


def _validate(data, manifest):
    sample = manifest["sample"]
    if (not isinstance(data, dict)
            or set(data) != {"kind", "manifest_digest", "total", "responses", "corrections"}
            or data["kind"] != "jjm.desk-review.v1" or data["manifest_digest"] != desk_data.fingerprint(manifest)
            or type(data["total"]) is not int or data["total"] != len(sample)):
        raise ValueError("Expected a review download for the frozen desk manifest.")
    first, second = data["responses"], data["corrections"]
    if (not isinstance(first, list) or not isinstance(second, list) or not 0 < len(first) <= len(sample)
            or len(second) > len(sample) or (second and len(first) < len(sample))):
        raise ValueError("Submit a first pass before a second look. Each pass must follow the exercise order.")

    def count(n):
        return type(n) is int and 0 <= n < 2**53

    for phase in (first, second):
        for row, entry in zip(phase, sample):
            if (not isinstance(row, dict) or set(row) != {"id", "choice", "elapsed_ms", "interruptions", "lead_opened"}
                    or type(row["id"]) is not int or row["id"] != entry[0]
                    or row["choice"] not in (*OPTIONS, "defer")
                    or not count(row["elapsed_ms"]) or not count(row["interruptions"])
                    or type(row["lead_opened"]) is not bool or (row["lead_opened"] and entry[4] is None)):
                raise ValueError("Invalid response, timing, lead use or item order in the review download.")


def read_review(path: Path) -> dict:
    """Aggregate a partial or complete local download against the frozen community tags."""
    manifest = json.loads(desk_data.MANIFEST.read_bytes())
    with path.open("rb") as stream:
        try:
            data = parse_json_bytes(stream.read(MAX_REQUEST_BYTES + 1))
        except (RequestError, RecursionError, ValueError):
            raise ValueError("Expected a valid UTF-8 JSON review download up to 1 MiB.") from None
    _validate(data, manifest)
    sample = manifest["sample"]
    first, second = data["responses"], data["corrections"]

    def summarize(rows):
        deferred = [r for r in rows if r["choice"] == "defer"]
        matches = sum(r["choice"] == entry[1] for r, entry in zip(rows, sample))
        return dict(submitted=len(rows), complete=len(rows) == len(sample),
                    matches=matches, misses=len(rows) - len(deferred) - matches, deferred=len(deferred),
                    active_s=sum(r["elapsed_ms"] for r in rows) / 1000,
                    deferred_s=sum(r["elapsed_ms"] for r in deferred) / 1000,
                    interruptions=sum(r["interruptions"] for r in rows),
                    leads_opened=sum(r["lead_opened"] for r in rows))

    changes = dict(corrected=0, spoiled=0, other_section_changes=0, newly_deferred=0,
                   resolved_to_match=0, resolved_to_miss=0)
    for a, b, entry in zip(first, second, sample):
        old, new, label = a["choice"], b["choice"], entry[1]
        if old == new:
            continue
        if new == "defer":
            changes["newly_deferred"] += 1
        elif old == "defer":
            changes["resolved_to_match" if new == label else "resolved_to_miss"] += 1
        elif new == label:
            changes["corrected"] += 1
        elif old == label:
            changes["spoiled"] += 1
        else:
            changes["other_section_changes"] += 1

    return dict(kind="jjm.desk-review-summary.v1", total=len(sample), first_pass=summarize(first),
                second_look={**summarize(second), **changes},
                combined_active_s=sum(r["elapsed_ms"] for r in first + second) / 1000,
                note="Matches use community tags. Active time includes deferrals and excludes pauses. "
                     "Corrections and spoiled answers compare two section choices. "
                     "The second look measures rereading. Downstream repair time remains unmeasured.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Prepare a blind review or summarize a local download.")
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("make", help="create a new offline exercise from the verified archive")
    make.add_argument("--archive", required=True, type=Path)
    make.add_argument("--out", required=True, type=Path, help="new HTML file under a private working directory")
    read = commands.add_parser("read", help="print aggregate results for a partial or complete review")
    read.add_argument("results", type=Path, help="JSON file downloaded from this exercise")
    args = parser.parse_args(argv)
    try:
        if args.command == "read":
            print(json.dumps(read_review(args.results), indent=2))
        else:
            manifest, _, test, leads = desk_data.scenario(args.archive)
            items = [dict(id=i, title=title, lead=leads[i]) for i, _, title, _ in test]
            args.out.parent.mkdir(parents=True, exist_ok=True)
            print(write_review(args.out, items, desk_data.fingerprint(manifest)))
    except FileExistsError:
        parser.error("Choose a new HTML path. The existing file was left unchanged.")
    except (OSError, BadZipFile):
        parser.error("Check that the input is readable and any output directory is writable.")
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
