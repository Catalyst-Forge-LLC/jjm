import pytest

from trials import rules_scores as s


def example():
    tags = dict.fromkeys(range(100), "crime")
    before = dict(choices=tags | {0: "politics", 93: "sports"}, order=list(tags), conflicts=[])
    after = dict(choices=tags | {0: "politics", 99: "sports"}, order=list(tags), conflicts=[])
    measured = dict(ids=["R02"], opened=[93], hits=[[93, ["R02"]], [99, ["R02"]]])
    return tags, before, after, measured


def test_same_accuracy_can_hide_unreviewed_regressions(monkeypatch):
    monkeypatch.setattr("trials.verify_uncertainty.DRAWS", 20)
    report, _ = s.compare(*example(), [10, 11], 3, 10, 100)
    assert report["new_outside"] == report["fixed_outside"] == 1
    assert report["first"]["approval_s"] == 180
    assert report["first"]["serial_saved_s"] == -291
    assert report["existing"]["serial_saved_s"] == -191
    assert report["ten"]["serial_saved_s"] == -300
    assert report["first"]["serial_break_even"] is None


def test_fixed_queue_and_unreviewed_fix(monkeypatch):
    monkeypatch.setattr("trials.verify_uncertainty.DRAWS", 20)
    tags, before, after, measured = example()
    after["choices"][99] = "crime"
    result, inputs = s.compare(tags, before, after, measured, [10, 11], 2, 10, 100)
    assert result["fixed_outside"] == 1 and result["new_outside"] == 0
    assert result["first"]["ongoing_serial_saved_s"] == pytest.approx(179)
    assert result["first"]["serial_break_even"] == 2
    assert sum(inputs["flags"]) == 1
    assert result["paired"]["reviewed_pp"]["estimate"] == pytest.approx(1)


def test_reject_partial_queue():
    tags, before, *_ = example()
    before["order"].pop()
    with pytest.raises(ValueError):
        s.batch(tags, before, 0)
