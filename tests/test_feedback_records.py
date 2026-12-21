"""The study can be inspected and scored without a model server or news archive."""
import sys

import pytest

from trials import feedback_scores as scores

TRIALS = scores.stream.run.HERE
STATIC = TRIALS.parent / "site" / "static"


def test_offline_study_export(monkeypatch, tmp_path):
    report, csv, page = (tmp_path/name for name in ("scores.json", "blocks.csv", "viewer.html"))
    monkeypatch.setattr(sys, "argv", ["scores", "--report", str(report), "--csv", str(csv),
                                      "--viewer", str(page)])
    scores.main()
    models = scores.read(report)["models"]
    assert scores.read(report) == scores.read(TRIALS/"feedback-report.json")
    assert csv.read_text(encoding="utf8") == (STATIC/"benchmarks/feedback-blocks.csv").read_text(encoding="utf8")
    assert page.read_text(encoding="utf8") == (STATIC/"feedback-costs.html").read_text(encoding="utf8")
    assert len(csv.read_text().splitlines()) == 415
    assert [m["pilot"] for m in models.values()] == [False, True, False]
    assert not any(m["beats_freeze"] for m in models.values())
    assert models["route"]["jev_calls"] == 426
    assert models["route"]["paths"]["base"]["mean"]["correct"] == 998
    assert models["cpu"]["guarded_vs"]["base"]["serial_s"]["positive"] == 0
    for model in models.values():
        paths = model["paths"]
        assert all(p["mean"]["reviews"] == 114 for p in paths.values())
        assert all(p["mean"]["serial_s"] > 0 for p in paths.values())
        for key in ("n", "correct", "after", "proposals", "retired", "outside", "human_s"):
            assert paths["frozen"]["early"][key] == paths["guarded"]["early"][key]


def test_reuse_diagnostic_reconciles_with_changed_decisions():
    models = scores.read(TRIALS/"feedback-report.json")["models"]
    for model, modes in scores.read(TRIALS/"feedback-reuse.json").items():
        for mode, r in modes.items():
            path = models[model]["paths"][mode]["mean"]
            assert sum(r[k] for k in ("unused", "helpful", "even", "harmful")) == pytest.approx(path["proposals"])
            assert r["changes"] == path["changed"]
            assert r["fix_in"] + r["fix_out"] == pytest.approx(path["fixes"])
            assert r["loss_in"] + r["loss_out"] == pytest.approx(path["losses"])
            assert r["loss_out"] == path["new_outside"]
