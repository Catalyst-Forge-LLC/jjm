"""Retrospective UCI split. June 2014 was part of the earlier studies' training pool."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from trials import news_timing as news
from trials.wiki_data import fingerprint

MANIFEST = Path(__file__).with_name("recall-manifest.json")
START = int(datetime(2014, 6, 1, tzinfo=timezone.utc).timestamp() * 1000)
END = news.CUT


def partition(rows):
    """Deduplicate globally in archive order. Even a discarded row can disqualify a whole story."""
    periods = defaultdict(set)
    ids, seen = set(), set()
    counts, candidates, june = Counter(), [], {}
    for uid, title, label, story, stamp in rows:
        if uid in ids:
            raise ValueError("Repeated UCI ID")
        ids.add(uid)
        period = "train" if stamp < START else "june" if stamp < END else "later"
        periods[story].add(period)
        key = " ".join(title.casefold().split())
        if not key or key in seen:
            continue
        seen.add(key)
        if period == "train" and counts[story] < 4:
            candidates.append((uid, title, label, story))
            counts[story] += 1
        elif period == "june":
            june.setdefault(story, (uid, title, label, story, stamp))

    crossing = {story for story, windows in periods.items() if len(windows) > 1}
    train = [r for r in candidates if r[3] not in crossing]
    stream = sorted((r for i, r in june.items() if i not in crossing), key=lambda r: (r[4], r[0]))
    if not train or not stream:
        raise ValueError("Incomplete UCI recall split")

    def digest(text):
        return hashlib.sha256(text.encode("utf8")).hexdigest()

    manifest = dict(archive=news.SOURCE, cut_ms=START, end_ms=END, crossing=len(crossing),
                    train_n=len(train), train_counts=dict(Counter(r[2] for r in train)),
                    train_stories=len({r[3] for r in train}), train_digest=fingerprint(train),
                    stream_n=len(stream), stream_counts=dict(Counter(r[2] for r in stream)),
                    stream=[[uid, label, stamp, digest(title), digest(story)]
                            for uid, title, label, story, stamp in stream])
    return manifest, train, stream


def split(archive, *, freeze=False):
    manifest, train, stream = partition(news.records(archive))
    if not freeze and fingerprint(manifest) != fingerprint(json.loads(MANIFEST.read_bytes())):
        raise ValueError("UCI recall inputs differ from frozen sample")
    return manifest, train, stream


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("--freeze", action="store_true")
    args = cli.parse_args()
    manifest, _, stream = split(args.archive, freeze=args.freeze)
    if args.freeze:
        with MANIFEST.open("x", encoding="utf8", newline="\n") as f:
            json.dump(manifest, f, separators=(",", ":"))
            f.write("\n")
    print(fingerprint(manifest))
    print("Training", manifest["train_n"], "from", manifest["train_stories"], "stories", manifest["train_counts"])
    print("Stream", manifest["stream_n"], manifest["stream_counts"], "Crossing", manifest["crossing"])
    print(*(datetime.fromtimestamp(r[4] / 1000, timezone.utc).isoformat() for r in (stream[0], stream[-1])))
