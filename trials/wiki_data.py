"""Rebuild a title-only, chronologically separated Wikinews sample. No inference."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from zipfile import ZipFile

from jjm.compile import RENDERING_DIGEST
from trials.news_timing import BELOW, CRITERION, OPTIONS, ROOT, SIZE
from trials.paired import DIGEST, TAG

MANIFEST = Path(__file__).with_name("wiki-manifest.json")
ARCHIVE = "26778e41ed7113fa0771b62f39781a3ffee81ef6d60d2c81be7401de152fb292"
SECTIONS = {"economy and business": "business", "science and technology": "technology",
            "culture and entertainment": "entertainment", "health": "health"}
PLAN = dict(archive=ARCHIVE, model=DIGEST, tag=TAG, threshold=BELOW, sections=SECTIONS,
            methods=["SHRD", "HRSJ", "RSH"], criterion=CRITERION, rendering=RENDERING_DIGEST,
            size=SIZE, train_before="2013-01-01", test_from="2015-01-01", timeout_ms=180000,
            small=json.loads((ROOT / "examples/routing/profiles.json").read_bytes())["profiles"][0])


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def ordering(round_number):
    return sorted(range(SIZE), key=lambda i: fingerprint(["order", round_number, i]))


def records(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE:
        raise ValueError("Wikinews archive differs from the protocol")
    with ZipFile(archive) as source:
        rows = json.loads(source.read("megarhyme-wikinews.json"))
    if len(rows) != 21403:
        raise ValueError("Incomplete source")
    return rows


def story_groups(candidates):
    """Connected components of similar titles. No labels in the grouping rule."""
    parent, tokens, times = {}, {}, {}
    index = defaultdict(list)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, day, title, _ in candidates:
        words = set(re.findall(r"\w{3,}", title.casefold())) - {
            "the", "and", "for", "from", "with", "has", "new", "after", "over", "says",
            "its", "are", "into", "wikinews", "interviews", "about", "that", "this"}
        parent[i], tokens[i], times[i] = i, words, day
        shared = Counter(j for w in words for j in index[w])
        for j, n in shared.items():
            if n >= 2 and (2*n >= len(words | tokens[j]) or
                           (abs((day-times[j]).days) <= 21 and n >= 3)):
                parent[find(i)] = find(j)
        for word in words:
            index[word].append(i)
    groups = defaultdict(list)
    for row in candidates:
        groups[find(row[0])].append(row)
    return list(groups.values())


def eligible_groups(rows):
    counts, candidates, seen = Counter(), [], set()
    for i, record in enumerate(rows, 1):
        labels = SECTIONS.keys() & set(record["categories"])
        if len(labels) != 1:
            counts["ambiguous" if labels else "outside"] += 1
            continue
        title = record["title"].strip()
        key = " ".join(re.findall(r"\w+", title.casefold()))
        if not key or not record.get("date"):
            counts["missing"] += 1
            continue
        day = date.fromisoformat(record["date"])
        if key in seen:
            counts["duplicate"] += 1
            continue
        seen.add(key)
        candidates.append((i, day, title, SECTIONS[labels.pop()]))

    return story_groups(candidates), counts


def partition(rows):
    groups, counts = eligible_groups(rows)
    train, later = [], []
    for group in groups:
        if all(d.isoformat() < PLAN["train_before"] for _, d, _, _ in group):
            target = train
        elif all(d.isoformat() >= PLAN["test_from"] for _, d, _, _ in group):
            target = later
        else:
            counts["buffer_or_crossing"] += len(group)
            continue
        # Do not substitute an older version because its label is convenient.
        target.append(max(group, key=lambda r: (r[1], -r[0])))
        counts["other_group_members"] += len(group)-1
    train.sort(key=lambda r: r[0])
    later.sort(key=lambda r: fingerprint(["sample", r[0]]))
    return train, later, dict(counts)


def identity(row):
    i, day, title, label = row
    return [i, label, day.isoformat(), hashlib.sha256(title.encode()).hexdigest()]


def dataset(archive):
    train, later, counts = partition(records(archive))
    if len(later) < SIZE or set(r[3] for r in train) != set(OPTIONS):
        raise ValueError("Incomplete training or test sample")
    test = later[:SIZE]
    totals = Counter(r[3] for r in train)
    manifest = dict(plan=PLAN, excluded=counts, train_counts=dict(totals),
                    train_digest=fingerprint(list(map(identity, train))),
                    majority=max(OPTIONS, key=totals.get), eligible_later=len(later),
                    later_counts=dict(Counter(r[3] for r in later)), test=list(map(identity, test)))
    return train, test, manifest


def verified(archive):
    train, test, manifest = dataset(archive)
    # An independently frozen list determines completeness, ordering, labels and title versions.
    if manifest != json.loads(MANIFEST.read_bytes()):
        raise ValueError("Source, evidence or policy differs from frozen manifest")
    return train, test, manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--freeze", type=Path, help="create a new manifest at an unused path")
    args = parser.parse_args()
    train, test, manifest = (dataset if args.freeze else verified)(args.archive)
    if args.freeze:
        with args.freeze.open("x", encoding="utf8", newline="\n") as stream:
            json.dump(manifest, stream, separators=(",", ":"))
            stream.write("\n")
    print("manifest", fingerprint(manifest), "train", len(train), "test", len(test))
    print("exclusions", manifest["excluded"], "eligible", manifest["later_counts"])
    print("sample", Counter(r[3] for r in test))
