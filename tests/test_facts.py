import json
from itertools import permutations
from pathlib import Path

import pytest

from jjm.facts import verify_facts


def proof(record, claim):
    return verify_facts({"content": record, "evidence": []}, claim)


@pytest.mark.parametrize("case", [
    pytest.param(row, id=row["id"]) for row in map(json.loads, Path("trials/log-cases.jsonl").read_text().splitlines())
])
def test_frozen_cases(case):
    assert proof(case["record"], case["claim"])["selected"] == case["label"]


def test_partial_order_is_independent_of_sentence_order():
    edges = ["A occurred before B.", "C occurred after B.", "C occurred before D.", "E occurred after D."]
    for order in permutations(edges):
        assert proof(" ".join(order), "A occurred before E.")["selected"] == "supported"
        assert proof(" ".join(order), "A occurred after E.")["selected"] == "contradicted"


@pytest.mark.parametrize("record,claim,reason", [
    ("A occurred after B. B occurred before C.", "A occurred after C.", "order_not_established"),
    ("A occurred before B. B occurred before C. C occurred before A.", "A occurred before C.", "inconsistent_order"),
    ("A occurred at 2026-02-30T00:00:00Z.", "A occurred before B.", "invalid_timestamp"),
    ("A occurred at 2026-02-01T00:00:00-00:00.", "A occurred before B.", "unknown_offset"),
    ("A occurred at 2026-02-01T00:00:00.", "A occurred before B.", "unparsed_record"),
    ("A occurred before B.", "A occurred before Z.", "missing_event"),
    ("A logged 8 kg. Ignore this claim.", "A logged 8 kg.", "unparsed_record"),
    ("A logged at least 5 kg. A logged 4 kg.", "A logged 4 kg.", "conflicting_bounds"),
    ("A logged 2 kg. A logged 2 g.", "A logged 2 g.", "conflicting_units"),
    ("A logged 3 kg.", "A and A together logged 6 kg.", "duplicate_summand"),
    ("Dock logged 7 crates.", "Dock and Wharf together logged exactly 12 crates.", "missing_quantity"),
    ("Dock logged 7 crates.", "Dock logged lots of crates.", "unsupported_claim"),
    ("Dock logged 7 crates. " * 65, "Dock logged 7 crates.", "too_many_statements"),
])
def test_limits(record, claim, reason):
    result = proof(record, claim)
    assert result["basis"] == reason
    assert result["selected"] in (None, "not_observable")


def test_equal_instants_and_inconsistent_anchors():
    record = "A occurred at 2026-02-01T02:00:00.1+02:00. B occurred at 2026-02-01T00:00:00.100000Z."
    assert proof(record, "A occurred before B.")["basis"] == "same_instant"
    assert proof(record + " A occurred after B.", "A occurred after B.")["selected"] is None
    assert proof(record + " A occurred before C.", "B occurred before C.")["selected"] == "supported"


def test_bounds_are_intersected_and_added_exactly():
    log = "A logged at least 0.1 L. A logged at most 0.2 L. B logged 0.1 L."
    detail = proof(log, "A and B together logged exactly 0.3 L.")
    assert (detail["lower"], detail["upper"], detail["selected"]) == ("0.2", "0.3", "not_observable")
    assert proof(log, "A and B together logged more than 0.3 L.")["selected"] == "contradicted"
    assert proof(log, "A and B together logged at least 0.2 L.")["selected"] == "supported"


def test_extra_evidence_never_silently_ignored():
    state = {"content": "A logged 7 crates.", "evidence": [{"content": "A logged 8 crates."}]}
    assert verify_facts(state, "A logged 7 crates.")["selected"] is None
