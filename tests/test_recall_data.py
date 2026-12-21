"""Archive-order title selection and strict UTC story boundaries, without inference."""
import hashlib
import json

import pytest

from trials import recall_data as recall
from trials.recall_data import END, START


@pytest.fixture
def rows():
    return [(i, f"Earlier {i}", "health", "old", START - 1) for i in range(6)] + [
        (6, "Left boundary", "business", "left", START - 1),
        (7, "Left boundary", "business", "left", START),  # duplicate still excludes the group
        (8, "Right boundary", "health", "right", END - 1),
        (9, "   ", "health", "right", END),  # blank still excludes the group
        (10, "Midnight in July", "business", "future", END),
        (11, " EARLIER   5 ", "health", "a", START),  # sixth training headline still deduplicates
        (12, "First survivor", "health", "a", END - 1),
        (13, "Earlier event time", "health", "a", START + 1),
        (15, "Tie two", "technology", "b", START),
        (14, "Tie one", "entertainment", "c", START),
    ]


def test_preserve_first_four_then_one_per_story_excluding_both_boundaries(rows):
    m, train, stream = recall.partition(iter(rows))
    assert train == [r[:4] for r in rows[:4]]
    assert [r[0] for r in stream] == [14, 15, 12]
    assert m["train_stories"] == 1 and m["crossing"] == 2
    assert m["stream"][-1] == [12, "health", END - 1, hashlib.sha256(b"First survivor").hexdigest(),
                               hashlib.sha256(b"a").hexdigest()]
    assert "Earlier" not in json.dumps(m) and "First survivor" not in json.dumps(m)
    with pytest.raises(ValueError, match="Repeated UCI ID"):
        recall.partition(rows + [rows[-1]])
    with pytest.raises(ValueError, match="Incomplete"):
        recall.partition(rows[:6])


def test_wrong_archive_or_modified_stream_cannot_pass(tmp_path, monkeypatch, rows):
    archive = tmp_path / "wrong.zip"
    archive.write_bytes(b"unexpected source")
    with pytest.raises(ValueError, match="Wrong UCI archive"):
        recall.split(archive, freeze=True)
    monkeypatch.setattr(recall.news, "records", lambda _: iter(rows))
    monkeypatch.setattr(recall, "MANIFEST", tmp_path / "manifest.json")
    m, *_ = recall.split(archive, freeze=True)
    recall.MANIFEST.write_text(json.dumps(m))
    assert recall.split(archive)[0] == m
    rows[-1] = (*rows[-1][:-1], START + 1)
    with pytest.raises(ValueError, match="frozen sample"):
        recall.split(archive)


def test_frozen_june_membership_and_order():
    m = json.loads(recall.MANIFEST.read_bytes())
    assert recall.fingerprint(m) == "5ac97e13e4655df000b6515dee7b7b31b0e748c3e7b554ad198286092eec6888"
    assert (m["cut_ms"], m["end_ms"], m["crossing"]) == (START, END, 0)
    assert m["train_n"] == sum(m["train_counts"].values()) == 18528
    assert m["train_stories"] == 4697
    stream = m["stream"]
    assert len(stream) == m["stream_n"] == sum(m["stream_counts"].values()) == 1125
    for col in (0, 3, 4):
        assert len({row[col] for row in stream}) == len(stream)
    order = [(r[2], r[0]) for r in stream]
    assert order == sorted(order) and START <= order[0][0] <= order[-1][0] < END
