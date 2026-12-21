from dataclasses import replace

import pytest

from trials.feedback_learn import Feedback, Rule, Story
from trials.recall_memory import Memory, controls

TECH = Rule("business", "technology", "word", "road", False)
HEALTH = Rule("business", "health", "word", "desk", False)


def sample(i, block, rules=(TECH,), queued=False):
    return Story(i, block, ("business", "technology", "health", "entertainment"),
                 .1, queued, rules)


def draft(mode, rule=TECH):
    m = Memory(mode)
    for b in (1, 2):
        s = sample(b, b, (rule,), True)
        a = m.decide(s)
        assert a.answer == s.original
        assert m.close(b, [s], [Feedback(a, rule.target, True, "review")]) == (b-1, 0)
    return m


def test_dormancy_first_use_and_single_permission_until_withdrawal():
    now, wait = [draft(k) for k in ("immediate", "wait")]
    assert len(now.requests) == 1 and now.requests[0]["uid"] is None
    assert not wait.requests and not wait.active
    other = sample(3, 3, rules=())
    assert now.decide(other) == wait.decide(other)
    wait.close(3, [other], [])
    s = sample(4, 4, queued=True)
    a = wait.decide(s)
    assert now.decide(s) == a and a.answer == "technology"
    assert wait.decide(sample(5, 4)).applied == (TECH,)
    assert len(wait.requests) == 1
    ev = wait.requests[0]
    assert (ev["fixes"], ev["losses"], ev["lag"], ev["triggers"]) == ([1, 2], [], 2, 2)
    wait.close(4, [s], [Feedback(a, "business", True, "review")])
    assert not wait.active and not wait.pending
    assert wait.decide(sample(6, 5)).answer == "business"
    assert ev["losses"] == [] and len(wait.requests) == 1


def test_late_replacement_can_invalidate_silent_support():
    m = draft("selective")
    old = m.observations[1]
    m.close(3, [], [Feedback(old.action, "business", True, "repair")])
    current = sample(4, 4)
    assert m.decide(current).answer == "business"
    event, = m.requests
    assert not event["accepted"] and event["fixes"] == [2] and event["losses"] == [1]
    assert not m.active and not m.pending
    m.decide(sample(5, 4))
    assert len(m.requests) == 1


def test_declines_when_new_case_disagrees_and_does_not_resubmit():
    m = draft("selective", HEALTH)
    assert m.decide(sample(3, 3, (HEALTH,))).answer == "business"
    assert not m.requests[0]["accepted"] and HEALTH in m.used
    assert m.decide(replace(sample(4, 3, (HEALTH,)),
                            ranking=("business", "health", "technology", "entertainment"))).answer == "business"
    assert len(m.requests) == 1


def test_overlapping_drafts_do_not_turn_into_duplicate_edits():
    for mode in ("case", "wait"):
        m = draft(mode)
        m.pending[HEALTH] = 2
        m.support[HEALTH] = {8: 1}
        s = sample(3, 3, (TECH, HEALTH))
        a = m.decide(s)
        assert a.answer == s.original and not a.applied
        assert a.conflict == (mode == "wait")
        if mode == "wait":
            assert len(m.requests) == 2
        else:
            assert a.story.queued and not s.queued and not m.active
            m.decide(replace(s, uid=4, queued=True))
            assert [r["uid"] for r in m.requests] == [3, 4]


def test_fixed_budget_controls_exclude_already_checked_items():
    items = [replace(sample(i, 3, queued=i == 1), gap=i*.01) for i in range(1, 12)]
    assert [a.story.uid for a in controls(items, "gap", 2, 2) if a.story.queued] == [1, 2, 3]
    selection = controls(items, "random", 3, 4)
    assert selection == controls(items, "random", 3, 4)
    assert sum(a.story.queued for a in selection) == 5
    with pytest.raises(ValueError):
        controls(items, "gap", 3, 11)
