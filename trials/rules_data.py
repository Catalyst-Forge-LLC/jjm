"""A time split for proposing editorial rules and checking them on unused years."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from trials import verify_data as source
from trials.wiki_data import ARCHIVE, fingerprint, identity, records

HERE = Path(__file__).parent
MANIFEST = HERE / "rules-manifest.json"
GROUPS = ("discovery", "validation", "test")
PLAN = dict(archive=ARCHIVE, criterion=source.CRITERION, train_through=2008,
            discovery=[2009, 2010], sample=700, validation=[2011, 2012, 2013],
            test=[2014, 2015, 2018], extractor="verify-first-prose-v1")


def partition(groups):
    train, batches = [], {name: [] for name in GROUPS}
    for group in groups:
        years = {r[1].year for r in group}
        row = max(group, key=lambda r: (r[1], -r[0]))
        if max(years) <= PLAN["train_through"]:
            train.append(row)
        for name in GROUPS:
            if years.issubset(PLAN[name]):
                batches[name].append(row)
    for name, rows in batches.items():
        rows.sort(key=lambda r: fingerprint(["ambiguity", name, r[0]]))
    batches["discovery"] = batches["discovery"][:PLAN["sample"]]
    return sorted(train), batches


def first(text):
    items = source.passages(text)
    return items[0][1] if items else ""


def split(archive, *, freeze=False):
    raw = records(archive)
    train, batches = partition(source.eligible_groups(raw))

    def entry(row):
        lead = first(raw[row[0]-1]["text"])
        return identity(row) + [fingerprint(lead) if lead else ""]

    all_rows = dict(train=train, **batches)
    ids = [r[0] for rows in all_rows.values() for r in rows]
    if (len(ids) != len(set(ids)) or len(train) != 5172 or len(batches["discovery"]) != PLAN["sample"]
            or len(batches["test"]) != 391 or any(
                {r[3] for r in rows} != source.OPTIONS.keys() for rows in all_rows.values())):
        raise ValueError("Incomplete rule study or repeated IDs")
    m = dict(plan=PLAN, train_n=len(train), train=fingerprint([entry(r) for r in train]),
             counts={k: dict(Counter(r[3] for r in rows)) for k, rows in all_rows.items()},
             **{k: [entry(r) for r in rows] for k, rows in batches.items()})
    if not freeze and m != json.loads(MANIFEST.read_bytes()):
        raise ValueError("Rule study inputs differ from frozen sample")
    return m, train, batches, raw


def check_overlap(train, batches, raw):
    """Check the actual leads used for training, validation and rule application."""
    from trials.evidence_overlap import overlap

    earlier = train + batches["discovery"] + batches["validation"]
    result = overlap(earlier, batches["test"], raw, extract=lambda text: source.passages(text)[:1])
    result["passage_limit"] = 1
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("--freeze", action="store_true")
    cli.add_argument("--overlap", action="store_true")
    args = cli.parse_args()
    manifest, *rows = split(args.archive, freeze=args.freeze)
    if args.freeze:
        with MANIFEST.open("x", encoding="utf8", newline="\n") as stream:
            json.dump(manifest, stream, separators=(",", ":"), ensure_ascii=False)
            stream.write("\n")
    print(fingerprint(manifest), manifest["counts"])
    if args.overlap:
        print(json.dumps(check_overlap(*rows), indent=2))
