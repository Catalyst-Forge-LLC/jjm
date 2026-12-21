"""Freeze the wholly unused 2013-14 story groups from the pinned Wikinews archive."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from trials import desk_data, wiki_data
from trials.wiki_data import fingerprint

HERE = Path(__file__).parent
MANIFEST = HERE / "evidence-manifest.json"
RESULTS = HERE / "evidence-results.json"
N = 163
BUDGET = 16
LIMIT = 5
SCHEDULE = ["TLPFAR", "RAFPLT", "PFTRLA"]
PLAN = dict(source=wiki_data.PLAN, previous="c668cd0f5c841fe74fd19e447610cee1b3be3736555e2de3f52fe85f4f713074",
            period=[2013, 2014], n=N, candidates=LIMIT, cap=desk_data.CAP, reviews=BUDGET,
            assumptions=desk_data.PLAN["assumptions"], schedule=SCHEDULE,
            selector="max-absolute-gap-between-title-finalists-v1")


def passages(text, limit=LIMIT):
    """Keep distinct bounded lines of article prose with their original one-based line number."""
    items, seen = [], set()
    for line, raw in enumerate(text.splitlines(), 1):
        value = desk_data.lead(raw)
        if value and value not in seen:
            items.append((line, value))
            seen.add(value)
            if len(items) == limit:
                break
    return items


def order(rnd, ids):
    return sorted(ids, key=lambda i: fingerprint(["evidence", rnd, i]))


def training_digest(train, raw):
    """Bind the extracted prose as well as the title to the earlier desk manifest."""
    entries = []
    for row in train:
        value = desk_data.lead(raw[row[0]-1]["text"])
        entries.append(wiki_data.identity(row) + [fingerprint(value) if value else None])
    return fingerprint(entries)


def split(archive, freeze=False):
    raw = wiki_data.records(archive)
    train, test, later = [], [], []
    for group in wiki_data.eligible_groups(raw)[0]:
        years = {day.year for _, day, *_ in group}
        entry = max(group, key=lambda r: (r[1], -r[0]))
        if max(years) < 2013:
            train.append(entry)
        elif min(years) >= 2015:
            later.append(entry)
        elif years.issubset(PLAN["period"]):
            test.append(entry)
    train.sort(key=lambda r: r[0])
    test.sort(key=lambda r: r[0])
    later.sort(key=lambda r: fingerprint(["sample", r[0]]))
    desk = json.loads(desk_data.MANIFEST.read_bytes())
    prior = json.loads(wiki_data.MANIFEST.read_bytes())
    identity = wiki_data.identity
    if (fingerprint(desk) != PLAN["previous"] or fingerprint(prior) != desk["plan"]["prior"]
            or prior["plan"] != wiki_data.PLAN or training_digest(train, raw) != desk["train"]
            or fingerprint(list(map(identity, train))) != prior["train_digest"]
            or list(map(identity, later)) != prior["test"] + [row[:4] for row in desk["sample"]]
            or len(test) != N or {r[0] for r in test} & {r[0] for r in train + later}):
        raise ValueError("Prior cohorts or frozen policy changed")

    # Verify availability and revisions once. The timed methods do their own extraction.
    sample = []
    for row in test:
        available = passages(raw[row[0]-1]["text"])
        if not available or available[0][1] != desk_data.lead(raw[row[0]-1]["text"]):
            raise ValueError("Expected the existing desk lead for every frozen article")
        sample.append(identity(row) + [[[line, fingerprint(text)] for line, text in available]])
    manifest = dict(plan=PLAN, train=prior["train_digest"], train_n=len(train), sample=sample)
    if not freeze and manifest != json.loads(MANIFEST.read_bytes()):
        raise ValueError("Changed article, text, order or policy")
    return manifest, train, test, raw


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--freeze", type=Path)
    args = parser.parse_args()
    manifest, _, test, _ = split(args.archive, args.freeze is not None)
    if args.freeze:
        with args.freeze.open("x", encoding="utf8", newline="\n") as out:
            json.dump(manifest, out, separators=(",", ":"))
            out.write("\n")
    print("manifest", fingerprint(manifest), "tags", Counter(r[3] for r in test),
          "available", Counter(len(r[4]) for r in manifest["sample"]))
