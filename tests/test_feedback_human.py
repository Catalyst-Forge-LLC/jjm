"""Synthetic outcomes only. These are software checks, never human observations."""
from dataclasses import FrozenInstanceError
from math import nextafter

import pytest

from trials.feedback_human import Review, effort, review

RANKING = ("sports", "politics", "crime", "disasters")


def test_unqueued_answers_stay_untouched_and_residuals_are_read_only():
    for answer in RANKING:
        out = review(17, 0, "crime", answer, RANKING, False, fix=1, spoil=1)
        assert out == Review(answer, False, answer != "crime", False, False)
    with pytest.raises(FrozenInstanceError):
        out.after = "crime"


def test_fix_and_spoil_are_exclusive_even_for_nonleading_answers():
    assert review(5, 1, "crime", "sports", RANKING, True, fix=1, spoil=1) == (
        Review("crime", True, False, True, False))
    assert review(5, 1, "crime", "sports", RANKING, True, fix=0, spoil=1) == (
        Review("sports", False, True, False, False))
    assert review(5, 1, "sports", "sports", RANKING, True, spoil=1) == (
        Review("politics", True, True, False, True))
    assert review(5, 1, "crime", "crime", RANKING, True, spoil=1).after == "sports"
    assert review(5, 1, "crime", "crime", RANKING, True, spoil=0).after == "crime"


def test_fixed_draws_are_paired_across_policies_and_do_not_depend_on_call_order():
    # Frozen draws for seed 0 and story 11. Threshold equality does not edit.
    u, v = .9144632524137436, .2995138642142525
    assert not review(11, 0, "a", "b", ("b", "a"), True, fix=u).fixed
    assert not review(11, 0, "a", "a", ("b", "a"), True, spoil=v).spoiled
    assert review(11, 0, "crime", "politics", RANKING, True, fix=nextafter(u, 1)).fixed
    assert review(11, 0, "crime", "crime", RANKING, True, spoil=nextafter(v, 1)).spoiled
    for seed in (0, 1, 199):
        first = [review(i, seed, "a", "b", ("a", "b"), True).fixed for i in (11, 17)]
        review(42, seed, "crime", "sports", RANKING, False)
        second = [review(i, seed, "sports", "crime", RANKING, True).fixed for i in (17, 11)]
        assert first == second[::-1] == {0: [False, True], 1: [True, False], 199: [True, True]}[seed]


def test_charge_every_edit_including_spoils_and_all_remaining_repairs():
    assert effort(3, 2, 4, 2) == dict(review_s=45, correction_s=60, downstream_s=720, approval_s=120, human_s=945)
    assert effort(0, 0, 1, 0)["human_s"] == 180
    assert effort(4, 3, 1, 2, review_s=0, change_s=.5, repair_s=10, proposal_s=3)["human_s"] == 17.5


@pytest.mark.parametrize("override", [
    dict(seed=-1), dict(seed=200), dict(uid=True), dict(queued=1), dict(fix=1.1), dict(spoil=float("nan")),
    dict(ranking=("a", "a", "b")), dict(ranking=("a", "c")), dict(ranking=("b", "c")),
])
def test_reject_invalid_review_configuration(override):
    options = dict(uid=11, seed=0, tag="a", answer="b", ranking=["a", "b"], queued=True)
    with pytest.raises(ValueError):
        review(**{**options, **override})


@pytest.mark.parametrize("override", [
    dict(edits=2), dict(proposals=-1), dict(residual=True), dict(review_s=-1), dict(change_s=float("inf")),
])
def test_reject_inconsistent_counts_and_times(override):
    with pytest.raises(ValueError):
        effort(**{**dict(reviews=1, edits=0, residual=0, proposals=1), **override})
