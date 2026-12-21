"""Bound results from the locked experiment, without reading article text or running models."""
import pytest

from trials import verify_scores as s
from trials.verify_fit import GRID, LOCAL, MODELS, read
from trials.verify_work import priority_ids


def test_recorded_verification_outputs(tmp_path, monkeypatch):
    trials = s.load_trials(GRID, LOCAL)
    saved = read(MODELS)
    # Full bootstrap draws are checked separately. Recompute their centers here.
    monkeypatch.setattr("trials.verify_uncertainty.DRAWS", 10)
    report, inputs, paths = s.summarize(trials, saved, read(s.confirm.CONFIRM))
    recorded = read(GRID.with_name("verify-report.json"))
    for name, comparison in report["comparisons"].items():
        for key, result in comparison["paired"].items():
            result.pop("interval")
            recorded["comparisons"][name]["paired"][key].pop("interval")
    assert report == recorded
    assert not report["advance"]
    assert report["repeat"]["same_passage"] == 20 and report["repeat"]["final_changes"] == 0
    assert report["metrics"]["T"]["hits"] == 190 and report["metrics"]["G"]["hits"] == 189
    assert report["evidence"]["hindsight"]["fixable_stories"] == 2
    assert report["comparisons"]["G.risk-T.mixed"]["serial_saved_s"] == pytest.approx(-77.426207)
    static = GRID.parents[1] / "site/static"
    assert s.decisions(trials[0], trials[3]["test"], paths) == (
        static / "benchmarks/verify-decisions.csv").read_text(encoding="utf8")
    calculator = s.write_calculator(tmp_path / "costs.html", inputs)
    assert calculator.read_text(encoding="utf8") == (static / "verify-costs.html").read_text(encoding="utf8")


def test_change_alerts_select_the_same_three_title_errors():
    trials = s.load_trials(GRID, LOCAL)
    paths = s.replay(trials, read(MODELS))
    wrong = {i for i, y, *_ in trials[0]["test"] if paths["T"]["choices"][i] != y}
    baseline = set(paths["T"]["ranking"]["mixed"][:20])
    alerted = {i for i, line in paths["C"]["selected"].items() if line}
    assert wrong & baseline == wrong & alerted == {20874, 20898, 20997}
    assert len(priority_ids(paths["T"]["choices"])) == 40
