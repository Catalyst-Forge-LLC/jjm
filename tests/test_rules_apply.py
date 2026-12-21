from copy import deepcopy
from dataclasses import asdict

import pytest

from trials import rules_apply as a, rules_mine as m


def example():
    rows = {i: [i, 0, [.8, .2, 0, 0] if i != 2 else [.4, .6, 0, 0], 100] for i in (1, 2, 3)}
    conditions = [m.Condition("politics", "crime", "lead", "word", "appeal", False),
                  m.Condition("politics", "disasters", "title", "word", "storm", False)]
    rules = [dict(id=f"R0{i}", condition=asdict(c), screen=i == 1, validation=dict(n=6, fixes=5, losses=i-1))
             for i, c in enumerate(conditions, 1)]
    draft = dict(study="test", rules=rules, lexicon={})
    titles = {1: "Storm", 2: "Election", 3: "Hearing"}
    text = "The appeal from last year was finally heard at court earlier this week."
    measured = a.run(draft, {}, rows, titles, lambda i: text)
    return draft, rows, measured


def test_conflict_fallback_and_alert_order():
    draft, rows, measured = example()
    results = a.replay(draft, {}, rows, measured)
    assert results["all"]["conflicts"] == [1]
    assert results["base"]["choices"][1] == results["all"]["choices"][1] == "politics"
    assert results["screen"]["choices"][1] == "crime"
    assert results["base"]["order"] == results["screen"]["order"] == [2, 1, 3]
    assert results["alert"]["order"] == [1, 3, 2]
    assert results["alert"]["choices"] == results["base"]["choices"]
    assert measured["paths"]["all"]["opened"] == [1, 3]
    assert measured["paths"]["all"] == measured["paths"]["balance"]


def test_boundaries_and_reject_record_changes():
    assert a.balanced(dict(n=5, fixes=3, losses=1))
    assert not a.balanced(dict(n=6, fixes=3, losses=1))
    assert not a.balanced(dict(n=5, fixes=3, losses=2))
    draft, rows, measured = example()
    for field, value in [("ns", 0), ("hits", []), ("signature", ""), ("opened", [3]), ("ids", ["X"])]:
        bad = deepcopy(measured)
        bad["paths"]["all"][field] = value
        with pytest.raises(ValueError):
            a.replay(draft, {}, rows, bad)
    with pytest.raises(ValueError):
        a.conditions(draft, ["R01", "R01"])


def test_no_rules_means_identical_paths_and_no_read():
    draft, rows, _ = example()
    draft["rules"] = []
    measured = a.run(draft, {}, rows, dict.fromkeys(rows, ""), lambda i: 1/0)
    assert all(r == measured["paths"]["base"] for r in measured["paths"].values())
    assert a.replay(draft, {}, rows, measured)["screen"]["conflicts"] == []
