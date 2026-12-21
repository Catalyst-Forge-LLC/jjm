"""Synthetic title-only cues for feedback. No archive or model is needed."""
import hashlib
import json

import pytest

from trials.feedback_features import audit, build, vocabulary
from trials.wiki_data import fingerprint


def test_training_votes_are_distinct_stories_and_inclusive_at_seventy_percent():
    train = []
    for i in range(10):
        title = "Boundary" + (" Minority" if i != 6 else "")
        train.append((i, title, "health" if i < 7 else "business", i))
    # The second word has six of nine health votes. Repeating the first story
    # must not qualify it or give the third word five different stories.
    train += [(20 + i, "Minority repeated repeated", "health", 0) for i in range(6)]
    assert vocabulary(train) == {"boundary": "health"}
    with pytest.raises(ValueError, match="conflicting"):
        vocabulary(train + [(99, "Other", "business", 0)])


def test_unseen_singletons_empty_titles_and_per_section_distinct_counts():
    train = [(i, "Capital profit", "business", i) for i in range(5)]
    train += [(10 + i, "Clinic", "health", 10 + i) for i in range(5)]
    title = (35, "Capital CAPITAL clinic, profit, café")
    features = build(train, [title, (12, "123 an")])
    hashes = sorted(hashlib.sha256(s.encode()).hexdigest() for s in ("capital", "clinic", "profit", "café"))
    assert features["vocab_n"] == 3
    assert features["rows"][0][:3] == [35, hashes, [2, 0, 0, 1]]
    assert features["rows"][1][:3] == [12, [], [0] * 4]
    assert "capital" not in json.dumps(features)
    assert build(train, [title])["rows"][0][:3] == features["rows"][0][:3]
    manifest = {"stream": [[35], [12]]}
    result = audit(dict(features, manifest=fingerprint(manifest)), manifest)
    assert result[35] is features["rows"][0] and result[12] is features["rows"][1]


@pytest.mark.parametrize("field,value", [
    (0, True), (0, 2), (1, ["headline"]), (1, ["a"*64] * 2), (1, ["f"*64, "0"*64]),
    (2, [0, 0, 0]), (2, [False, 0, 0, 0]), (2, [-1, 0, 0, 0]), (2, [1, 0, 0, 1]),
    (3, 0), (3, True),
])
def test_audit_rejects_bad_rows(field, value):
    manifest = {"stream": [[1]]}
    data = dict(manifest=fingerprint(manifest), **build([], [(1, "Singleton")]))
    audit(data, manifest)
    data["rows"][0][field] = value
    with pytest.raises(ValueError):
        audit(data, manifest)


def test_audit_rejects_reordering_missing_rows_and_invalid_metadata():
    manifest = {"stream": [[1], [2]]}
    data = dict(manifest=fingerprint(manifest), **build([], [(1, ""), (2, "")]))
    for change in (dict(rows=data["rows"][::-1]), dict(rows=[]), dict(manifest="changed"),
                   dict(vocab_n=True), dict(vocab_ns=0), dict(title="leak")):
        with pytest.raises(ValueError):
            audit(data | change, manifest)
