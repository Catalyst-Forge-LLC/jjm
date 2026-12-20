"""Build the previously untouched remainder of the English Wikinews sample."""
from __future__ import annotations

import argparse
from collections import Counter
from html import unescape
import json
from pathlib import Path
import re

from trials import wiki_data as wiki
from trials.wiki_data import fingerprint

MANIFEST = Path(__file__).with_name("desk-manifest.json")
RESULTS = Path(__file__).with_name("desk-results.json")
N = 105
SCHEDULE = ["SHRCEL", "LERCHS", "RLSHEC"]
CAP = 320
BUDGET = 10
PLAN = dict(source=wiki.PLAN, prior="be512abf607860ff7d64280fe2d4cbb97288c426cf83d49a00440736fff56a73",
            size=N, lead_cap=CAP, schedule=SCHEDULE, reviews=BUDGET, spot_checks=2,
            assumptions=dict(review_s=15, correction_s=30, downstream_s=180, fix_rate=0.80, spoil_rate=0.02))
HEADING = re.compile(r"^(?:economy and business|health|science and technology|culture and entertainment)(?=[A-Z])",
                     re.ASCII)
ARTIFACT = re.compile(r"(?:\b(?:image|photo|credit|file|category|source)s?\s*:|[{}|<>]|https?://|\w+=)", re.I)


def lead(text):
    """Use one bounded prose line, never topic metadata. Suspicious fragments get no lead."""
    for line in unescape(unescape(text or "")).splitlines():
        line = " ".join(line.split())
        if len(line) < 60 or len(line.split()) < 10:
            continue
        if (ARTIFACT.search(line) or re.search(r"[a-z][A-Z]", line.split()[0])
                or HEADING.match(line[:1].lower() + line[1:])):
            return ""
        return line if len(line) <= CAP else line[:CAP+1].rsplit(" ", 1)[0][:CAP]
    return ""


def content(title, excerpt):
    return f"{title}\n\n{excerpt}" if excerpt else title


def order(round_id):
    return sorted(range(N), key=lambda i: fingerprint(["desk", round_id, i]))


def scenario(archive, freeze=False):
    previous = json.loads(wiki.MANIFEST.read_bytes())
    if fingerprint(previous) != PLAN["prior"] or previous["plan"] != wiki.PLAN:
        raise ValueError("Prior sample or settings changed")
    source = wiki.records(archive)
    train, later, _ = wiki.partition(source)
    if (fingerprint(list(map(wiki.identity, train))) != previous["train_digest"]
            or list(map(wiki.identity, later[:wiki.SIZE])) != previous["test"]):
        raise ValueError("Prior split differs")
    test = later[wiki.SIZE:]
    prior = {row[0] for row in previous["test"]}
    if len(test) != N or prior.intersection(row[0] for row in test):
        raise ValueError("Expected only the unused later groups")
    leads = {i: lead(source[i-1].get("text")) for i, *_ in train + test}

    def entry(row):
        excerpt = leads[row[0]]
        return wiki.identity(row) + [fingerprint(excerpt) if excerpt else None]

    manifest = dict(plan=PLAN, train=fingerprint(list(map(entry, train))),
                    train_n=len(train), train_fallback=sum(not leads[r[0]] for r in train),
                    sample=list(map(entry, test)))
    if not freeze and manifest != json.loads(MANIFEST.read_bytes()):
        raise ValueError("Source revisions, order, excerpts or labels differ from the frozen desk sample")
    return manifest, train, test, leads


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--freeze", type=Path)
    args = parser.parse_args()
    manifest, _, test, leads = scenario(args.archive, freeze=bool(args.freeze))
    if args.freeze:
        with args.freeze.open("x", encoding="utf8", newline="\n") as stream:
            json.dump(manifest, stream, separators=(",", ":"))
            stream.write("\n")
    print("manifest", fingerprint(manifest), "fallbacks", manifest["train_fallback"],
          sum(not leads[i] for i, *_ in test), "tags", Counter(r[3] for r in test))
