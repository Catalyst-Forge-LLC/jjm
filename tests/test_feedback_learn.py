import pytest

from trials.feedback_learn import Action, Feedback, Learner, Rule, Story, signals

ORDER = ("business", "health", "technology", "entertainment")
KEY = Rule("business", "health", "runner", "", False)


def story(i, block=None, queued=True):
    return Story(i, block or i, ORDER, .7, queued, (KEY,))


def inspect(learner, s, label="health"):
    a = learner.decide(s)
    return Feedback(a, label, a.answer != label, "review")


def test_signal_boundaries_and_exclusion():
    pool = list(signals(ORDER, .50, ["launch"], [1, 2, 0, 1]))
    assert KEY in pool and all(not k.narrow and k.target != k.source for k in pool)
    assert len([k for k in pool if k.kind == "double"]) == 1
    assert len(list(signals(ORDER, .49, ["launch"], [1, 2, 0, 1]))) == 2*len(pool)


def test_repeat_evidence_must_span_blocks_and_apply_only_later():
    model = Learner("guarded")
    group = [story(1), story(2, 1)]
    assert model.close(1, group, [inspect(model, s) for s in group]) == (0, 0)
    assert model.decide(story(3, 2)).answer == "business"
    assert model.close(2, [story(3, 2)], [inspect(model, story(3, 2))]) == (1, 0)
    assert model.decide(story(4, 3)).answer == "health"
    assert model.close(3, [story(4, 3)], [inspect(model, story(4, 3))]) == (0, 0)
    assert len(model.support[KEY]) == 3
    assert model.close(4, [story(5, 4)], [inspect(model, story(5, 4), "business")]) == (0, 1)
    assert not model.active and KEY in model.used
    assert model.close(5, [story(6, 5)], [inspect(model, story(6, 5))]) == (0, 0)


def test_missing_feedback_counts_as_exposure_and_same_uid_cannot_vote_twice():
    model = Learner("guarded")
    s = story(1)
    event = inspect(model, s)
    model.close(1, [s, story(3, 1), story(4, 1), story(5, 1)], [event])
    assert model.close(2, [story(2)], [inspect(model, story(2))]) == (0, 0)
    with pytest.raises(ValueError):
        model.observe(Feedback(event.action, "business", True, "repair"), 2)
    model.close(3, [], [Feedback(event.action, "business", True, "repair")])
    assert list(model.support[KEY]) == [2] and model.confirmed[KEY] == 1
    with pytest.raises(ValueError):
        model.observe(Feedback(event.action, "business", True, "repair"), 3)


def test_limited_and_frozen_reject_ineligible_learning():
    for name in ("limited", "frozen", "guarded"):
        model = Learner(name)
        for b in (10, 11):
            s = story(b, queued=False)
            model.close(b, [s], [])
            model.close(b+2, [], [Feedback(model.decide(s), "health", True, "repair")])
        assert bool(model.active) == (name == "guarded")
    with pytest.raises(ValueError):
        Learner("checked").observe(inspect(Learner("base"), story(6, queued=False)), 6)


def test_conflict_and_no_last_block_approval():
    model = Learner("eager")
    other = KEY._replace(target="technology")
    model.active.update([KEY, other])
    result = model.decide(Story(1, 1, ORDER, .21, True, (KEY, other)))
    assert result.conflict and result.answer == "business" and not result.applied
    new = Learner("eager")
    assert new.close(1, [story(1)], [inspect(new, story(1))], final=True) == (0, 0)
