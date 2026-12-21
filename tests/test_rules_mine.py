from dataclasses import replace
from random import Random

from trials import rules_mine as m


def test_vocabulary_counts_an_article_once():
    rows = [(i, None, "These judges judge appeals judges", "crime" if i <= 7 else "politics")
            for i in range(1, 11)]
    body = lambda i: "The news here will cover the three judges and their views on cases today."
    lexicon = m.vocabulary(rows, body)
    assert lexicon["judges"] == lexicon["appeals"] == "crime" and "the" not in lexicon
    assert m.vocabulary(rows[:4], body) == {}
    assert m.vocabulary(rows[1:], body) == {}


def test_application_and_discovery_have_identical_conditions():
    rng = Random(27)
    lexicon = {"judges": "crime", "appeals": "crime", "president": "politics"}
    title = "The president of the court met the judges"
    body = "The appeals court's judges held a meeting on this development earlier this week."
    trials = [[rng.random() for _ in range(4)] for _ in range(30)] + [[.75, .25, 0, 0]]
    universe = set()
    for w in trials:
        universe.update(m.candidates(w, title, m.first(body), lexicon))
    pool = dict(enumerate(universe))
    for w in trials:
        hits, _ = m.matching(pool, w, title, lambda: body, lexicon)
        assert {pool[h] for h in hits} == set(m.candidates(w, title, m.first(body), lexicon))


def test_no_body_when_ruled_out_and_conflicting_targets_keep_original():
    a = m.Condition("politics", "crime", "title", "word", "appeal", False)
    b = replace(a, target="disasters")
    c = replace(a, source="crime", field="lead")
    pool = {"a": a, "b": b, "c": c}
    hits, opened = m.matching(pool, [.7, .3, 0, 0], "New appeal", lambda: 1/0, {})
    assert hits == ["a", "b"] and not opened
    assert m.resolve("politics", pool, hits) == "politics"
    assert m.resolve("politics", pool, ["a"]) == "crime"
    assert m.resolve("politics", pool, []) == "politics"


def test_all_matching_cases_and_independent_screen():
    rows = [(i, None, "appeal ruling", y) for i, y in enumerate(["crime", "crime", "politics"])]
    predictions = {i: [i, 0, [.6, .4, 0, 0], 1] for i, *_ in rows}
    pool, stats = m.propose(rows, predictions, lambda i: "", {})
    assert list(pool) == ["R01"] and stats["distinct_fixes"] == 2
    trial, = m.history(pool, {"discovery": rows, "validation": rows[:2]},
                       {"discovery": predictions, "validation": predictions}, lambda i: "", {})
    assert trial["discovery"] == {"n": 3, "fixes": 2, "losses": 1}
    assert trial["screen"] and not m.screening(trial["discovery"])
    assert not m.screening({"n": 1, "fixes": 1, "losses": 0})
    assert not m.screening({"n": 4, "fixes": 2, "losses": 0})
    assert m.propose(rows[1:], predictions, lambda i: "", {})[0] == {}
