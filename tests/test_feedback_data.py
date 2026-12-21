"""The feedback split uses original IDs and timestamps, never model outputs."""
import hashlib
import json

import pytest

from trials import feedback_data as feedback
from trials.news_timing import CUT
from trials.wiki_data import fingerprint


@pytest.fixture
def stories(monkeypatch):
    monkeypatch.setattr(feedback.news, "SIZE", 1)
    rows = [(i, f"Old title {i}", "business", "early", CUT - 2) for i in range(6)]
    # The later duplicate still puts the entire crossing story out of bounds.
    rows += [
        (6, "Crossing", "business", "both", CUT - 1),
        (7, "Crossing", "business", "both", CUT),
        (8, "   ", "health", "blank", CUT),
        (9, "Seen before", "health", "d", CUT + 10),
        (10, "Same prior story", "health", "d", CUT),
        (11, " OLD   title 5 ", "health", "c", CUT),
        (12, "First survivor", "health", "c", CUT + 9),
        (13, "Earlier timestamp", "health", "c", CUT),
        (15, "Tie two", "technology", "b", CUT),
        (14, "Tie one", "business", "a", CUT),
    ]
    return rows


def test_preserves_original_training_and_excludes_complete_prior_stories(stories):
    original, prior, total, crossing = feedback.news.split(stories, size=1)
    assert [r[0] for r in prior] == [9]
    m, train, stream = feedback.partition(stories, [9])
    assert train == original and [r[0] for r in train] == [0, 1, 2, 3]
    assert m["crossing"] == crossing == 1 and m["later_stories"] == total == 4
    assert [r[0] for r in stream] == [14, 15, 12]
    assert m["stream"][-1] == [12, "health", CUT + 9, hashlib.sha256(b"First survivor").hexdigest(),
                               hashlib.sha256(b"c").hexdigest()]
    assert "Old title" not in json.dumps(m) and "First survivor" not in json.dumps(m)
    with pytest.raises(ValueError, match="Original UCI IDs"):
        feedback.partition(stories, [10])
    with pytest.raises(ValueError, match="Repeated UCI ID"):
        feedback.partition(stories + [stories[-1]], [9])


def test_rejects_archive_and_frozen_sample_changes(tmp_path, monkeypatch, stories):
    archive = tmp_path / "wrong.zip"
    archive.write_bytes(b"changed")
    previous = tmp_path / "previous.json"
    previous.write_text(json.dumps({"rows": [[9, "health"]]}))
    monkeypatch.setattr(feedback, "RESULTS", previous)
    with pytest.raises(ValueError, match="Wrong UCI archive"):
        feedback.split(archive)
    monkeypatch.setattr(feedback.news, "records", lambda _: iter(stories))
    frozen = tmp_path / "manifest.json"
    monkeypatch.setattr(feedback, "MANIFEST", frozen)
    m, *_ = feedback.split(archive, freeze=True)
    frozen.write_text(json.dumps(m))
    assert feedback.split(archive)[0] == m
    stories[-1] = (*stories[-1][:-1], CUT + 1)
    with pytest.raises(ValueError, match="frozen sample"):
        feedback.split(archive)


def test_frozen_stream_covers_all_remaining_stories_in_recorded_order():
    m = json.loads(feedback.MANIFEST.read_bytes())
    prior_ids = [uid for uid, _ in json.loads(feedback.RESULTS.read_bytes())["rows"]]
    stream = m["stream"]
    assert m["prior_ids_digest"] == fingerprint(prior_ids)
    assert m["prior_n"] == len(prior_ids) == feedback.news.SIZE
    assert m["train_n"] == sum(m["train_counts"].values()) == 23008
    assert m["stream_n"] == len(stream) == m["later_stories"] - len(prior_ids) == 1143
    assert len(set(prior_ids) | {r[0] for r in stream}) == m["later_stories"]
    assert len({r[3] for r in stream}) == len({r[4] for r in stream}) == len(stream)
    order = [(r[2], r[0]) for r in stream]
    assert order == sorted(order) and order[0][0] >= CUT
