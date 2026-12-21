"""Rebuild the unused UCI news stream in recorded UTC timestamp order, without inference."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from trials import news_timing as news
from trials.news_scores import RESULTS
from trials.wiki_data import fingerprint

MANIFEST = Path(__file__).with_name("feedback-manifest.json")


def partition(rows, prior_ids):
    """Select in archive order before sorting, including discarded rows in the boundary checks."""
    stamps, earlier, later = {}, set(), set()

    def tracked():
        for row in rows:
            uid, _, _, story, stamp = row
            if uid in stamps:
                raise ValueError("Repeated UCI ID")
            stamps[uid] = stamp
            (earlier if stamp < news.CUT else later).add(story)
            yield row

    train, pool, total, crossing = news.split(tracked(), size=None)
    if (len(prior_ids) != news.SIZE or any(type(uid) is not int for uid in prior_ids)
            or prior_ids != [row[0] for row in pool[:news.SIZE]]):
        raise ValueError("Original UCI IDs differ from the previous study")
    train_stories = {r[3] for r in train}
    pool_stories = {r[3] for r in pool}
    keys = {" ".join(r[1].casefold().split()) for r in train + pool}
    if (train_stories & later or pool_stories & earlier or len(pool_stories) != total
            or total <= news.SIZE or "" in keys or len(keys) != len(train) + total):
        raise ValueError("Incomplete stream, overlapping UCI stories or duplicate titles")

    stream = [(*r, stamps[r[0]]) for r in pool[news.SIZE:]]
    stream.sort(key=lambda r: (r[4], r[0]))

    def digest(text):
        return hashlib.sha256(text.encode("utf8")).hexdigest()

    manifest = dict(archive=news.SOURCE, cut_ms=news.CUT, crossing=crossing,
                    train_n=len(train), train_counts=dict(Counter(r[2] for r in train)),
                    train_stories=len(train_stories), train_digest=fingerprint(train),
                    later_stories=total, prior_n=len(prior_ids), prior_ids_digest=fingerprint(prior_ids),
                    stream_n=len(stream), stream_counts=dict(Counter(r[2] for r in stream)),
                    stream=[[uid, label, stamp, digest(title), digest(story)]
                            for uid, title, label, story, stamp in stream])
    return manifest, train, stream


def split(archive, *, freeze=False):
    prior_ids = [uid for uid, _ in json.loads(RESULTS.read_bytes())["rows"]]
    manifest, train, stream = partition(news.records(archive), prior_ids)
    if not freeze and fingerprint(manifest) != fingerprint(json.loads(MANIFEST.read_bytes())):
        raise ValueError("UCI feedback inputs differ from frozen sample")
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
    print("Training", manifest["train_n"], manifest["train_counts"])
    print("Prior", manifest["prior_n"], "Stream", manifest["stream_n"], manifest["stream_counts"])
    print(*(datetime.fromtimestamp(r[4] / 1000, timezone.utc).isoformat()
            for r in (stream[0], stream[-1])))
