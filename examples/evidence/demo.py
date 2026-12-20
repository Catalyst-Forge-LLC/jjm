"""Check the sources for a fictional news brief. No model, network, or publication."""
import json
from dataclasses import dataclass

from jjm.contract import load_request
from jjm.engine import evaluate
from jjm.profiles import synthetic_profile

SCOPE, SUBJECT = "city", "ferry-briefing"
AS_OF = "2026-04-08T11:00:00Z"
# The newsroom supplies this snapshot index separately from the retrieved notes and draft.
REVISIONS = {"bulletin": 2, "reporter": 1, "planner": 1, "desk": 1}


@dataclass(frozen=True)
class Note:
    source: str
    revision: int
    event_at: str  # Fixed-width UTC timestamps throughout this fixture.
    kind: str
    room: str
    scope: str = SCOPE
    subject: str = SUBJECT

    @property
    def ref(self):
        return f"{self.scope}/{self.subject}/{self.source}/r{self.revision}"


NOTES = (
    Note("bulletin", 1, "2026-04-08T10:00:00Z", "observation", "Elm Hall"),
    Note("bulletin", 2, "2026-04-08T10:00:00Z", "observation", "Oak Hall"),  # correction
    Note("reporter", 1, "2026-04-08T10:00:00Z", "observation", "Oak Hall"),
    Note("planner", 1, "2026-04-08T10:30:00Z", "plan", "Maple Hall"),
    Note("desk", 1, "2026-04-08T09:00:00Z", "observation", "Pine Hall"),  # arrived late
)


def current_sources(notes):
    """Resolve the snapshot before looking at the draft or its citations."""
    latest = {}
    for note in notes:
        if note.scope != SCOPE:
            raise ValueError("Unexpected newsroom scope")
        if note.subject != SUBJECT:
            continue
        expected = REVISIONS.get(note.source)
        if expected is None or note.revision > expected or note.event_at > AS_OF:
            raise ValueError("Refresh the snapshot index")
        if note.revision < expected:
            continue
        if latest.setdefault(note.source, note) != note:
            raise ValueError("Conflicting copies of one revision")
    if latest.keys() != REVISIONS.keys():
        raise ValueError("Missing a required source revision")
    observed = [n for n in latest.values() if n.kind == "observation"]
    if not observed:
        raise ValueError("No observed venue")
    last = max(n.event_at for n in observed)
    current = sorted((n for n in observed if n.event_at == last), key=lambda n: n.ref)
    if len({n.room for n in current}) != 1:
        raise ValueError("Conflicting current observations")
    return current


def check(notes, room, citations):
    try:
        current = current_sources(notes)
    except ValueError as exc:
        return {"status": "hold", "reason": str(exc), "jjm_gate": None}

    required = [n.ref for n in current]
    request = {
        "schema_version": "0.1", "request_id": "venue-check", "profile_id": "synthetic", "scope_id": SCOPE,
        "state": {"id": SUBJECT, "revision": "1", "observed_at": AS_OF,
                  "content": "Latest observations of the ferry briefing venue.",
                  "evidence": [{"id": n.ref, "observed_at": n.event_at, "kind": "observation",
                                "content": n.room} for n in current]},
        "criteria": [{"id": "venue", "version": "1", "kind": "assertion",
                      "question": f"The ferry briefing is in {room}.",
                      "required_evidence_ids": required, "accept_outcomes": []}],
        "requirements": {"validation": "not_required", "probability_calibration": "not_required",
                         "allowed_methods": [], "min_top_mass": None, "min_margin": None,
                         "require_verified_model_revision": False, "max_state_age_seconds": None},
        "timeout_ms": 30000,
    }
    validated = load_request(json.dumps(request).encode())
    result = evaluate(validated, {"synthetic": synthetic_profile()})["results"][0]
    # The synthetic prediction has no factual meaning. The app checks its own structured data.
    gate = result["acceptance"]["status"]
    reason = None
    if gate != "pass":
        reason = "JJM checks did not pass"
    elif set(citations) != set(required):
        reason = "Cite exactly the current observations"
    elif room != current[0].room:
        reason = "Draft venue disagrees with the observations"
    return {"status": "hold" if reason else "covered", "reason": reason, "jjm_gate": gate,
            "execution_mode": result["provenance"]["execution_mode"], "required": required}


if __name__ == "__main__":
    original, correction, reporter, *_ = NOTES
    for draft, room, citations in [
        ("Stale bulletin", original.room, [original.ref]),
        ("Missing corroboration", correction.room, [correction.ref]),
        ("Complete sources", correction.room, [correction.ref, reporter.ref]),
    ]:
        print(json.dumps({"draft": draft, **check(NOTES, room, citations)}))
