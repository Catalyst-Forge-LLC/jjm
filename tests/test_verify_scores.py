import csv
import io

import pytest

from trials import verify_scores as s


def test_separate_queues_and_extra_costs_on_identical_answers():
    labels = dict.fromkeys(range(40), "crime")
    choices = {**labels, 0: "sports", 1: "politics"}
    ranking = {"mixed": list(labels), "risk": list(reversed(labels))}
    counts, result = s.assess(labels, choices, ranking, {0}, 9.)
    assert counts["wrong"] == 2 and result["hits"] == 38 and result["random_caught"] == 1
    assert counts["queues"]["mixed"][:2] == [[1, 1], [1, 0]]
    assert result["none"]["serial_s"] == 369
    mixed = result["queues"]["mixed"]
    assert mixed["perfect"]["matches"] == 40 and mixed["perfect"]["serial_s"] == 369
    assert mixed["flat"]["matches"] == pytest.approx(38 + 1.6 - 18*.02)
    assert mixed["priority"]["serial_s"] - mixed["flat"]["serial_s"] == pytest.approx(.2*720)
    risk = result["queues"]["risk"]
    assert risk["flat"]["matches"] == 37.6
    assert risk["priority"]["serial_s"] - risk["flat"]["serial_s"] == pytest.approx(720)
    with pytest.raises(ValueError):
        s.assess(labels, {0: "sports"}, ranking, {0}, 9.)


def test_export_one_based_ranks_and_unread_body():
    grid = {1: {0: [1, 0, [.1, .9, 0, 0], 100]}}
    path = dict(ranking=dict.fromkeys(("mixed", "risk", "gap", "value"), [1]),
                selected={1: 0}, choices={1: "crime"}, opened=set(), scores={}, risks={1: .1})
    rows = list(csv.DictReader(io.StringIO(s.decisions({"test": [[1, "crime"]]}, grid, {"T": path}))))
    assert rows[0]["selection_score"] == "" and rows[0]["source_line"] == rows[0]["body_open"] == "0"
    assert rows[0]["risk_rank"] == rows[0]["matched"] == "1"
