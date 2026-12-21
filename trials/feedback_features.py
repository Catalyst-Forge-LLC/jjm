"""Extract feedback cues from historical sections and each incoming title, without predictions."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
from time import perf_counter_ns

from trials.feedback_data import split
from trials.news_timing import OPTIONS
from trials.rules_mine import words
from trials.wiki_data import fingerprint


def vocabulary(train):
    """Map readable words to sections locally. Count a word once per earlier story."""
    labels, terms = {}, defaultdict(set)
    for _, title, label, story in train:
        if label not in OPTIONS or labels.setdefault(story, label) != label:
            raise ValueError("Invalid or conflicting historical section")
        terms[story].update(words(title))

    votes = defaultdict(Counter)
    for story, tokens in terms.items():
        for token in tokens:
            votes[token][labels[story]] += 1
    lexicon = {}
    for token, counts in votes.items():
        n = sum(counts.values())
        label, count = counts.most_common(1)[0]
        if n >= 5 and 10 * count >= 7 * n:
            lexicon[token] = label
    return lexicon


def word_digest(word):
    return hashlib.sha256(word.encode("utf8")).hexdigest()


def build(train, titles):
    start = perf_counter_ns()
    lexicon = vocabulary(train)
    vocab_ns = perf_counter_ns() - start
    rows = []
    for uid, title in titles:
        start = perf_counter_ns()
        tokens = words(title)
        hashes = sorted(word_digest(w) for w in tokens)
        counts = Counter(lexicon[w] for w in tokens if w in lexicon)
        scores = [counts[label] for label in OPTIONS]
        rows.append([uid, hashes, scores, perf_counter_ns() - start])
    return dict(vocab_ns=vocab_ns, vocab_n=len(lexicon), rows=rows)


def audit(data, manifest):
    """Verify the public record. Rebuilding with the archive checks the cue values themselves."""
    if (type(data) is not dict or data.keys() != {"manifest", "vocab_ns", "vocab_n", "rows"}
            or data["manifest"] != fingerprint(manifest)
            or type(data["vocab_ns"]) is not int or data["vocab_ns"] <= 0
            or type(data["vocab_n"]) is not int or data["vocab_n"] < 0
            or type(data["rows"]) is not list or len(data["rows"]) != len(manifest["stream"])):
        raise ValueError("Invalid feedback features or incomplete stream")
    index = {}
    for row, expected in zip(data["rows"], manifest["stream"], strict=True):
        if type(row) is not list or len(row) != 4:
            raise ValueError("Invalid feedback row")
        uid, hashes, scores, ns = row
        if (type(uid) is not int or uid <= 0 or uid != expected[0] or uid in index
                or type(ns) is not int or ns <= 0
                or type(hashes) is not list
                or any(type(h) is not str or not re.fullmatch("[0-9a-f]{64}", h) for h in hashes)
                or hashes != sorted(set(hashes))
                or type(scores) is not list or len(scores) != len(OPTIONS)
                or any(type(n) is not int or n < 0 for n in scores)
                or sum(scores) > min(len(hashes), data["vocab_n"])):
            raise ValueError("Invalid feedback ID, word hashes, section counts or timing")
        index[uid] = row
    return index


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--june", action="store_true", help="Use the earlier recall study split")
    args = cli.parse_args()
    if args.june:
        from trials.recall_data import split as june_split

        expected = june_split
    else:
        expected = split
    manifest, train, stream = expected(args.archive)
    data = dict(manifest=fingerprint(manifest), **build(train, [(r[0], r[1]) for r in stream]))
    audit(data, manifest)
    with args.out.open("x", encoding="utf8", newline="\n") as f:
        json.dump(data, f, separators=(",", ":"))
        f.write("\n")
    print("Associated words", data["vocab_n"], "titles", len(data["rows"]))
    print("Vocabulary ns", data["vocab_ns"], "extraction ns", sum(r[3] for r in data["rows"]))
