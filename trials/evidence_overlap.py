"""Check the frozen evidence study for overlapping prose without emitting article text.

Run python -m trials.evidence_overlap <archive>. Compare the first five usable
passages per representative. Compare test to train and distinct test stories.
Labels and model decisions never participate in matching.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from trials.evidence_data import LIMIT, passages, split

WORDS = 5


def shingles(text):
    tokens = tuple(re.findall(r"\w+", text.casefold()))
    return tokens, {tokens[i:i+WORDS] for i in range(len(tokens)-WORDS+1)}


def overlap(train, test, raw, *, extract=passages):
    """Index test shingles only. Count each pair of passages once, even across repeated words."""
    test_index = defaultdict(list)
    indexed = {}
    pairs = []
    counts = {}
    affected = set()
    for cohort, stories in (("test", test), ("train", train)):
        total = 0
        for row, *_ in stories:
            for line, value in extract(raw[row-1]["text"] or ""):
                total += 1
                tokens, grams = shingles(value)
                shared = Counter(key for gram in grams for key in test_index.get(gram, ()))
                for (other, other_line), common in shared.items():
                    if row == other:
                        continue
                    prior_tokens, size = indexed[other, other_line]
                    union = len(grams) + size - common
                    if 10 * common < 3 * union:  # Inclusive 0.30, before rounding.
                        continue
                    affected.add(other)
                    if cohort == "test":
                        affected.add(row)
                    pairs.append(dict(test_row=other, test_line=other_line, other_cohort=cohort,
                                      other_row=row, other_line=line, common=common, union=union,
                                      jaccard=common/union, normalized_exact=tokens == prior_tokens))
                if cohort == "test":
                    indexed[row, line] = (tokens, len(grams))
                    for gram in grams:
                        test_index[gram].append((row, line))
        counts[cohort] = dict(stories=len(stories), passages=total)
    pairs.sort(key=lambda p: (p["test_row"], p["test_line"], p["other_row"], p["other_line"]))
    return dict(words=WORDS, threshold=0.30, passage_limit=LIMIT, counts=counts,
                test_train_pairs=sum(p["other_cohort"] == "train" for p in pairs),
                test_test_pairs=sum(p["other_cohort"] == "test" for p in pairs),
                normalized_exact_pairs=sum(p["normalized_exact"] for p in pairs),
                affected_test_rows=sorted(affected), pairs=pairs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    _, train, test, raw = split(args.archive)
    print(json.dumps(overlap(train, test, raw), indent=2))
