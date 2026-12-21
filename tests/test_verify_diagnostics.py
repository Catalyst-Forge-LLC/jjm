"""Synthetic choices only. Candidate order, line numbers and story sizes deliberately vary."""
import json

import pytest

from trials.verify_data import OPTIONS
from trials.verify_diagnostics import diagnostics


def inputs(rows, selections):
    labels = dict.fromkeys(rows, "sports")
    grid = {i: {line: [i, line, [float(choice == k) for k in OPTIONS], 1]
                for line, choice in choices.items()} for i, choices in rows.items()}
    paths = {}
    for key in "TAMDCG":
        selected = {i: selections.get(key, {}).get(i, 0) for i in rows}
        answers = {i: rows[i][line] for i, line in selected.items()}
        scores = {}
        for i, choices in rows.items():
            # Designed rankings make ROC areas easy to calculate by hand.
            if key in "DCG":
                scores[i] = {}
                for line, choice in choices.items():
                    if line:
                        scores[i][line] = {"D": float(choice != choices[0]), "C": .5,
                                           "G": float(choice != choices[0] and choice == "sports")}[key]
        paths[key] = dict(selected=selected, choices=answers, scores=scores)
    return labels, grid, paths


def example():
    rows = {1: {0: "politics", 8: "sports", 2: "politics"},
            2: {0: "sports", 5: "crime"},
            3: {0: "crime", 9: "sports", 3: "sports", 1: "politics"},
            4: {0: "sports", 3: "sports"},
            5: {0: "disasters"}}
    return inputs(rows, {"A": {1: 8, 2: 5, 3: 1, 4: 3}, "M": {1: 2, 2: 5},
                         "D": {1: 8, 3: 1}, "C": {1: 2, 3: 1}, "G": {1: 8, 3: 3}})


def test_paired_base_rates_half_credit_for_ties_and_distinct_story_ceiling():
    result = diagnostics(*example())
    assert json.loads(json.dumps(result, allow_nan=False)) == result
    assert result["pairs"] == dict(n=7, gain=3, loss=1, wrong_to_wrong=1, same=2, switch=5, net=2,
                                   rates=dict(gain=3/7, loss=1/7, wrong_to_wrong=1/7, same=2/7, switch=5/7))
    assert result["auc"] == {"D": dict(switch=1, gain=.75), "C": dict(switch=.5, gain=.5),
                             "G": dict(switch=.8, gain=1)}
    assert result["hindsight"] == dict(budget=20, title_hits=2, fixable_stories=2, hits=4, exact_hits=3)
    assert result["methods"]["T"]["hits"] == 2 and result["methods"]["T"]["n"] == 0
    a = result["methods"]["A"]
    assert [a[k] for k in ("gain", "loss", "wrong_to_wrong", "same")] == [1, 1, 1, 1]
    assert a["hits"] == 2 and a["n"] == 4


def test_compare_passages_on_identical_stories_with_uniform_per_story_control():
    result = diagnostics(*example())
    same = result["same_cases"]["G"]
    assert same["G"] == result["methods"]["G"]
    assert same["G"]["hits"] == 4
    assert same["D"]["gain"] == 1 and same["D"]["wrong_to_wrong"] == 1
    assert same["first"] == same["C"]  # All C scores tie. Choose the earliest source line.
    assert same["first"]["same"] == same["first"]["wrong_to_wrong"] == 1
    assert same["random"]["gain"] == pytest.approx(.5 + 2/3)
    assert same["random"]["wrong_to_wrong"] == pytest.approx(1/3)
    assert same["random"]["same"] == .5
    assert result["random_fixed"]["n"] == 4
    assert result["random_fixed"]["loss"] == 1


def test_budget_caps_both_oracle_and_uniform_control():
    rows = {i: {0: "politics", 3: "sports", 5: "sports"} for i in range(35)}
    result = diagnostics(*inputs(rows, {}))
    assert result["hindsight"]["fixable_stories"] == 35
    assert result["hindsight"]["hits"] == result["random_fixed"]["hits"] == 20
    assert result["auc"]["C"] == {"gain": None, "switch": None}


def test_title_fallback_and_first_maximum_in_frozen_option_order():
    labels, grid, paths = inputs({7: {0: "politics"}}, {})
    grid[7][0][2] = [.25] * 4
    result = diagnostics(labels, grid, paths)
    assert result["pairs"]["n"] == 0 and result["pairs"]["rates"]["gain"] is None
    assert result["auc"]["D"]["switch"] is None
    assert result["hindsight"]["hits"] == 0


def test_incomplete_scores_or_impossible_selection_cannot_change_the_population():
    labels, grid, paths = example()
    del paths["D"]["scores"][3][9]
    with pytest.raises(ValueError, match="score"):
        diagnostics(labels, grid, paths)
    labels, grid, paths = example()
    paths["G"]["selected"][3] = 1
    with pytest.raises(ValueError, match="selected"):
        diagnostics(labels, grid, paths)
