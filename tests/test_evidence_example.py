"""Application evidence policy for the fictional newsroom example."""
from dataclasses import replace

import pytest

from examples.evidence import demo

ORIGINAL, CORRECTION, REPORTER, PLAN, EARLY = demo.NOTES
CURRENT = [CORRECTION.ref, REPORTER.ref]


def test_retrieval_uses_revision_then_event_time_and_ignores_draft_citations(monkeypatch):
    seen = []

    def capture(request, profiles):
        seen.append(request)
        return evaluate(request, profiles)

    evaluate = demo.evaluate
    monkeypatch.setattr(demo, "evaluate", capture)
    other_story = replace(PLAN, subject="bus-station", kind="observation")
    notes = (other_story, *reversed(demo.NOTES))
    stale = demo.check(notes, ORIGINAL.room, [ORIGINAL.ref])
    complete = demo.check(notes, CORRECTION.room, CURRENT)
    assert stale["jjm_gate"] == complete["jjm_gate"] == "pass"
    assert stale["status"] == "hold"
    assert complete["status"] == "covered"
    assert complete["execution_mode"] == "synthetic"
    for request in seen:
        assert request["criteria"][0]["required_evidence_ids"] == CURRENT
        assert [e["id"] for e in request["state"]["evidence"]] == CURRENT
    assert seen[0]["state"] == seen[1]["state"]


@pytest.mark.parametrize("citations", [
    [], [CORRECTION.ref], [ORIGINAL.ref, REPORTER.ref], [*CURRENT, PLAN.ref], [*CURRENT, EARLY.ref],
    [CORRECTION.ref, replace(REPORTER, scope="sports").ref],
])
def test_passing_contract_cannot_fix_incomplete_or_stale_sources(citations):
    result = demo.check(demo.NOTES, CORRECTION.room, citations)
    assert result["jjm_gate"] == "pass"
    assert result["status"] == "hold"


def test_complete_citations_cannot_fix_the_wrong_room():
    assert demo.check(demo.NOTES, ORIGINAL.room, CURRENT)["status"] == "hold"


@pytest.mark.parametrize("notes", [
    (ORIGINAL, REPORTER, PLAN, EARLY),  # The index says a correction exists but retrieval missed it.
    (CORRECTION, replace(REPORTER, room="Cedar Hall"), PLAN, EARLY),
    (*demo.NOTES, replace(CORRECTION, room="Cedar Hall")),
    (*demo.NOTES, replace(REPORTER, scope="sports")),
    tuple(replace(n, kind="plan") for n in demo.NOTES),
    (*demo.NOTES, replace(CORRECTION, revision=3)),
])
def test_unresolved_snapshot_stops_before_evaluation(monkeypatch, notes):
    monkeypatch.setattr(demo, "evaluate", lambda *_: pytest.fail("Unexpected evaluation"))
    result = demo.check(notes, CORRECTION.room, CURRENT)
    assert result["status"] == "hold" and result["jjm_gate"] is None
