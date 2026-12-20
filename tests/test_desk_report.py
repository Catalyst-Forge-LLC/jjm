"""Reconcile reported decisions, simulated costs and call counts with the frozen trials."""
import json

import pytest

from trials import desk_calculator, desk_data, desk_gate, desk_scores
from trials.news_timing import ROOT


def test_desk_public_decisions_and_reported_tradeoffs(tmp_path):
    data = json.loads(desk_data.RESULTS.read_bytes())
    manifest = json.loads(desk_data.MANIFEST.read_bytes())
    expected_csv = ROOT / "site/static/benchmarks/desk-decisions.csv"
    assert desk_scores.paired_csv(data, manifest) == expected_csv.read_text(encoding="utf8")

    summary = desk_scores.summarize(data, manifest)
    saved = ROOT / "site/static/desk-costs.html"
    generated = desk_calculator.write_calculator(tmp_path / "new.html", summary["inputs"])
    assert generated.read_text(encoding="utf8") == saved.read_text(encoding="utf8")

    details = summary["detail"]
    for key, correct, calls, queued in zip("SHRCEL", [61, 89, 88, 75, 93, 91],
                                           [0, 105, 76, 0, 105, 63], [7, 6, 6, 5, 6, 6], strict=True):
        assert details[key]["changed"] == 0
        assert details[key]["correct"] == [correct]*3
        assert details[key]["calls"] == [calls]*3
        assert details[key]["in_review"] == [queued]*3
    for pair, saved in {"L-H": 360, "R-H": -180, "L-R": 540, "E-H": 720, "L-E": -360}.items():
        assert summary["contrasts"][pair]["human_saved_s"] == pytest.approx(saved)
    assert summary["contrasts"]["L-E"]["serial_break_even"] == pytest.approx(6.4949)
    assert summary["contrasts"]["R-H"]["serial_break_even"] == pytest.approx(16.4211471)
    for m in "HREL":
        assert details[m]["no_review"]["human_s"]-details[m]["estimated"]["human_s"] == pytest.approx(553.2)


def test_live_router_reproduces_frozen_selection_on_both_inputs():
    data = json.loads(desk_data.RESULTS.read_bytes())
    manifest = json.loads(desk_data.MANIFEST.read_bytes())
    labels, rounds = desk_scores.audit(data, manifest)
    assert len(labels) == 105
    for batch in rounds:
        for mode, small, large in ("RSH", "LCE"):
            for i, answer in batch[mode].items():
                assert answer.primary == pytest.approx(batch[small][i].top)
                assert answer.choice == batch[large if answer.calls else small][i].choice


def test_agreement_and_equal_volume_have_same_losses_on_each_saved_cohort():
    result = desk_gate.compare(json.loads(desk_gate.RESULTS.read_bytes()))
    for name, n, hits, calls, lost, swaps in (
            ("development", 105, 93, 82, [], 5), ("regression", 240, 223, 173, [21179], 14)):
        case = result[name]
        assert case["all_jev"]["calls"] == n and case["all_jev"]["correct"] == hits
        assert case["context"]["correct"] == hits-2
        assert case["swapped_per_side"] == len(case["only_both"]) == len(case["only_matched"]) == swaps
        assert not set(case["only_both"]).intersection(case["only_matched"])
        for method in ("both", "matched_count"):
            assert case[method]["calls"] == calls
            assert case[method]["different_from_jev"] == case[method]["losses"] == lost
            assert case[method]["correct"] == hits-len(lost)


@pytest.mark.parametrize("damage", ["version", "fit", "digest", "missing", "id", "hash", "score"])
def test_gate_rejects_invalid_evidence(damage):
    data = json.loads(desk_gate.RESULTS.read_bytes())
    if damage == "version":
        data["version"] += ".changed"
    elif damage == "fit":
        data["fitted"] -= 1
    elif damage == "digest":
        data["model"] = "a"*64
    elif damage == "missing":
        data["rows"].pop()
    elif damage == "id":
        data["rows"][0][0] = data["rows"][1][0]
    elif damage == "hash":
        data["rows"][0][1] = "z"*64
    else:
        data["rows"][0][3] = True
    with pytest.raises(ValueError):
        desk_gate.compare(data)
