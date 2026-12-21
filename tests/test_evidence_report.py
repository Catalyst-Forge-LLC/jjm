"""Reconcile the reported primary outcome, timing boundary and public downloads."""
import json

import pytest

from trials import evidence_data, evidence_scores
from trials.evidence_audit import audit, paired_csv
from trials.evidence_calculator import write_calculator
from trials.news_timing import ROOT


@pytest.fixture(scope="module")
def study():
    data = json.loads(evidence_data.RESULTS.read_bytes())
    manifest = json.loads(evidence_data.MANIFEST.read_bytes())
    return data, manifest, evidence_scores.summarize(data, manifest)


def test_every_reported_decision_and_calculator_match_saved_data(study, tmp_path):
    data, manifest, report = study
    static = ROOT / "site/static"
    csv = paired_csv(data, manifest)
    assert (static / "benchmarks/evidence-decisions.csv").read_text(encoding="utf8") == csv
    assert len(csv.splitlines()) == 3098
    rendered = write_calculator(tmp_path / "costs.html", report["inputs"])
    assert (static / "evidence-costs.html").read_text(encoding="utf8") == rendered.read_text(encoding="utf8")
    page = (ROOT / "site/pages/news.md").read_text(encoding="utf8")
    assert "/evidence-costs.html" in page and "/benchmarks/evidence-decisions.csv" in page


def test_main_evidence_contrast_matches_all_first_pass_records(study):
    data, manifest, report = study
    labels, runs = audit(data, manifest)
    first = {method: batches[0] for method, batches in runs.items()}
    m = report["inputs"]["methods"]
    details = report["detail"]
    for k, hits, reads, calls, queued in zip(
            "TLPFAR", [145, 142, 147, 142, 147, 146], [0, 163, 163, 114, 114, 114],
            [163]*5+[114], [7, 8, 5, 8, 6, 6], strict=True):
        assert (details[k]["correct"][0], m[k]["reads"], m[k]["calls"]) == (hits, reads, calls)
        assert details[k]["queued"][0] == queued
    assert report["different_passages"] == 97 and report["different_opened"] == 71
    assert sum(len(r.gaps) for r in first["A"].values()) == 509
    assert sum(len(r.gaps) for r in first["P"].values()) == 720
    assert all(first["A"][i].choice == first["P"][i].choice for i in labels)
    assert sorted(i for i in labels if first["A"][i].line) == sorted(i for i in labels if first["F"][i].line)
    assert report["evidence"]["P"]["live_replay_differences"] == []
    assert report["evidence"]["P"]["forgone"] == report["evidence"]["P"]["avoided"] == []
    assert report["evidence"]["P"]["ideal_correct"] == 151
    assert report["contrasts"]["A-L"]["losses"] == [19094]
    queues = {p["method"]: p["queue"] for p in data["runs"] if p["round"] == 0}
    assert [queues[m].index(19094)+1 for m in "AP"] == [4, 8]
    assert [queues[m].index(19436)+1 for m in "AP"] == [11, 28]
    assert report["detail"]["X"]["correct"] == [143]
    assert report["same_input"] == {"repeated_inputs": 423, "unstable": []}
    assert len(report["contrasts"]["A-L"]["gains"]) == 6
    assert 19328 in report["contrasts"]["A-L"]["gains"]
    assert report["reread"]["budgets"]["selective"]["P"]["random"]["hits"] == pytest.approx(146.4038)


def test_human_time_is_not_inferred_from_elapsed_seconds(study):
    _, _, report = study
    cost = report["detail"]["A"]["estimated"]
    assert cost["reviews"] == 16 and cost["caught"] == 6 and cost["escaped"] == 10
    assert cost["human_s"] == pytest.approx(2442.0)
    for pair, saved in {"A-L": 651.6, "A-T": 235.8, "A-P": 124.2, "R-A": -180}.items():
        item = report["contrasts"][pair]
        assert item["human_saved_s"] == pytest.approx(saved)
        a, b = pair.split("-")
        methods = report["inputs"]["methods"]
        assert item["serial_saved_s"] == pytest.approx(saved + methods[b]["machine_s"]-methods[a]["machine_s"])
