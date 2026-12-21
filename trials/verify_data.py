"""Build a fresh four-section split from the pinned English Wikinews snapshot.

Run python -m trials.verify_data <archive> to verify the frozen sample offline.
Only the grouping step sees category tags. Passage selection uses source text alone.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from html import unescape
import json
from pathlib import Path
import re
import unicodedata

from trials import desk_data, wiki_data
from trials.news_timing import QUESTION
from trials.wiki_data import fingerprint

MANIFEST = Path(__file__).with_name("verify-manifest.json")
TRAIN_N, CALIBRATION_N, N = 7372, 189, 198
LIMIT = 5
OPTIONS = dict(politics="Politics and conflicts", crime="Crime and law",
               disasters="Disasters and accidents", sports="Sports")
CRITERION = dict(id="section", version="1", kind="choice", question=QUESTION,
                 options=[dict(id=k, description=v) for k, v in OPTIONS.items()],
                 required_evidence_ids=[], accept_outcomes=[])
SECTIONS = {v.casefold(): k for k, v in OPTIONS.items()}
PLAN = dict(source="https://dsswmjkjiaz1z.cloudfront.net/assets/megarhyme-wikinews.json-RasbFjtS.zip",
            archive=wiki_data.ARCHIVE, member="megarhyme-wikinews.json",
            train_through=2013, calibration=[2016, 2017], test_from=2019, criterion=CRITERION,
            grouping="all-titles-whole-groups-v1", extractor="desk-with-section-guards-v1",
            candidates=LIMIT, cap=desk_data.CAP)

# Some headers are joined to body text. Check all sections, irrespective of the actual tag.
HEADINGS = tuple(s.replace(" ", "") for s in (*SECTIONS, *wiki_data.SECTIONS))
MARKUP = re.compile(r"__\w+__|\[\[|\]\]|\bwww\.|^\s*#redirect\b", re.I)


def heading(value):
    compact = re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value).casefold())
    return compact.startswith(HEADINGS)


def passages(text):
    """Return distinct eligible lines, preserving source order and original one-based IDs."""
    result, seen = [], set()
    for line, raw in enumerate((text or "").splitlines(), 1):
        if MARKUP.search(unescape(unescape(raw))):
            continue
        value = desk_data.lead(raw)
        if not value or heading(value) or value in seen:
            continue
        seen.add(value)
        result.append((line, value))
        if len(result) == LIMIT:
            break
    return result


def eligible_groups(raw):
    """Form components before excluding records so old articles can veto an entire group."""
    keys = [" ".join(re.findall(r"\w+", row["title"].casefold())) for row in raw]
    frequency = Counter(keys)
    dated = []
    for uid, (record, key) in enumerate(zip(raw, keys, strict=True), 1):
        if not key or not record.get("date"):
            continue
        title = record["title"].strip()
        tags = set(record["categories"])
        matches = SECTIONS.keys() & tags
        label = None
        if (len(matches) == 1 and tags.isdisjoint(wiki_data.SECTIONS) and frequency[key] == 1
                and not heading(unescape(unescape(title)))):
            label = SECTIONS[matches.pop()]
        dated.append((uid, date.fromisoformat(record["date"]), title, label))

    return (g for g in wiki_data.story_groups(dated) if all(row[3] is not None for row in g))


def partition(raw):
    train, calibration, test = [], [], []
    for group in eligible_groups(raw):
        years = {row[1].year for row in group}
        latest = max(group, key=lambda r: (r[1], -r[0]))
        if max(years) <= PLAN["train_through"]:
            train.append(latest)
        elif years.issubset(PLAN["calibration"]):
            calibration.append(latest)
        elif min(years) >= PLAN["test_from"]:
            test.append(latest)
    return sorted(train), sorted(calibration), sorted(test)


def entry(row, raw):
    lines = passages(raw[row[0]-1]["text"])
    return wiki_data.identity(row) + [[[line, fingerprint(value)] for line, value in lines]]


def split(archive, freeze=False):
    raw = wiki_data.records(archive)
    train, calibration, test = partition(raw)
    groups = dict(train=train, calibration=calibration, test=test)
    if (tuple(map(len, groups.values())) != (TRAIN_N, CALIBRATION_N, N)
            or len({r[0] for rows in groups.values() for r in rows}) != TRAIN_N + CALIBRATION_N + N
            or any({r[3] for r in rows} != OPTIONS.keys() for rows in groups.values())):
        raise ValueError("Incomplete or overlapping verification split")
    checks = [entry(row, raw) for row in calibration]
    sample = [entry(row, raw) for row in test]
    manifest = dict(plan=PLAN, train=fingerprint([entry(row, raw) for row in train]), train_n=len(train),
                    calibration=checks, calibration_digest=fingerprint(checks),
                    test=sample, test_digest=fingerprint(sample),
                    counts={name: dict(Counter(r[3] for r in rows)) for name, rows in groups.items()})
    if not freeze and manifest != json.loads(MANIFEST.read_bytes()):
        raise ValueError("Verification sample, policy, order or passage revisions changed")
    return manifest, train, calibration, test, raw


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--freeze", type=Path, help="write a new manifest at an unused path")
    args = parser.parse_args()
    manifest, train, calibration, test, raw = split(args.archive, freeze=args.freeze is not None)
    if args.freeze:
        with args.freeze.open("x", encoding="utf8", newline="\n") as stream:
            json.dump(manifest, stream, separators=(",", ":"), allow_nan=False)
            stream.write("\n")
    print("manifest", fingerprint(manifest), "counts", manifest["counts"])
    for name, rows in (("train", train), ("calibration", calibration), ("test", test)):
        print(name, len(rows), "passages", Counter(len(passages(raw[r[0]-1]["text"])) for r in rows))
