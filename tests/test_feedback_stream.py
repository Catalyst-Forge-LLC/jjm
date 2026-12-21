import pytest

from trials import feedback_stream as f
from trials.feedback_learn import Learner, Feedback, signals


def blocks(n=160, variant=0):
    ids = list(range(1, n+1))
    rows = {i: [i, 0, [.8, .2, 0., 0.], 20] for i in ids}
    cues = {i: [i, ["h"], [0, 1, 0, 0], 5] for i in ids}
    return f.prepare(ids, {"cpu": rows}, "cpu", cues, 100)


def test_delayed_returns_start_only_after_two_complete_blocks():
    b = blocks()
    tags = dict.fromkeys(range(1, 161), "technology")
    rows, events, log = f.simulate(b, tags, 0, "guarded", trace=True)
    assert [r["reviews"] for r in rows] == [5, 5, 5, 1]
    assert [r["returns"] for r in rows] == [0, 0, rows[0]["residual"], 0]
    assert all(r["residual"] + r["after"] == r["n"] for r in rows)
    limited, *_ = f.simulate(b, tags, 0, "limited")
    assert sum(r["returns"] for r in limited) == 0
    assert len(log) == 160


def test_later_labels_cannot_change_earlier_predictions_or_state():
    b = blocks(350)
    tags = dict.fromkeys(range(1, 351), "technology")
    results = [f.simulate(b, t, 7, "guarded", trace=True)
               for t in (tags, tags | dict.fromkeys(range(251, 351), "health"))]
    a, z = results
    assert a[2][:250] == z[2][:250]
    assert [r for r in a[1] if r["block"] <= 5] == [r for r in z[1] if r["block"] <= 5]
    assert a[1][0]["block"] == 4 and a[0][4]["active"] == 1
    assert a[2][200][3] == "technology"


def test_unique_cues_and_no_implicit_feedback():
    s = blocks()[0][0][-1]
    assert len(set(signals(s.ranking, s.gap, ["w", "w"], [0, 1, 0, 0]))) == len(s.rules)
    model = Learner("guarded")
    action = model.decide(s)
    with pytest.raises(ValueError):
        model.observe(Feedback(action, s.original, True, "repair"), 3)
    q = blocks()[0][0][0]
    with pytest.raises(ValueError):
        model.observe(Feedback(model.decide(q), "technology", True, "repair"), 3)


def test_routing_threshold_and_paired_seed_replay():
    rows = {1: [1, 0, [.7, .3, 0, 0], 1], 2: [2, 0, [.6, .4, 0, 0], 2]}
    large = {2: [2, 0, [0, .7, .2, .1], 50]}
    cues = {i: [i, [], [0]*4, 1] for i in rows}
    out = f.prepare(list(rows), dict(cpu=rows, jev=large), "route", cues, 5)
    assert out[0][-1] == 1
    assert [s.original for s in out[0][0]] == ["business", "technology"]
    paths = f.summarize(out, {1: "health", 2: "technology"}, seeds=2)
    assert all(p["example"]["journal"] == paths["base"]["example"]["journal"] for p in paths.values())
