"""Offline experiment integrity checks with invented decisions."""
import json

import pytest

from trials.evidence_audit import audit, paired_csv
from trials.evidence_data import MANIFEST, PLAN, N, fingerprint, order
from trials.evidence_run import PASSES, Decision, random_line
from trials.desk_scores import queue


def fixture():
    manifest = json.loads(MANIFEST.read_bytes())
    catalog = {r[0]: [line for line, _ in r[4]] for r in manifest["sample"]}
    fit = dict(fitted=3677, ns=100)
    data = dict(manifest=fingerprint(manifest), ollama="test", model=PLAN["source"]["model"],
                fits={"cpu": fit, "passage": fit}, warm_ns=500, runs=[])
    for rnd, m in PASSES:
        rows = {}
        for uid in order(rnd, catalog):
            lines = catalog[uid]
            top = .69 if uid % 2 else .70
            title = ("business", "health", top, .50) if m in "APFR" else (None,)*4
            opened = m in "LPX" or (m in "AFR" and top < .70)
            gaps = [.1] * len(lines) if opened and m in "PAR" else []
            line = random_line(uid, lines) if m == "X" else lines[0] if opened else 0
            calls = int(m != "R" or opened)
            rows[uid] = Decision(uid, "business", .50, top, calls, *title, line, gaps, 10, 100)
        data["runs"].append(dict(round=rnd, method=m, rows=list(map(list, rows.values())),
                                 queue=queue(rows), ns=20000, queue_ns=15))
    return data, manifest


def test_auditor_keeps_control_and_every_pass():
    data, manifest = fixture()
    labels, runs = audit(data, manifest)
    assert len(labels) == N and len(runs["A"]) == 3 and len(runs["X"]) == 1
    assert len(paired_csv(data, manifest).splitlines()) == 1 + 19*N


@pytest.mark.parametrize("damage", ["tag", "timing", "rank", "open", "skip", "count", "version",
                                    "primary", "pass", "control", "gaps", "order", "tied"])
def test_auditor_rejects_inconsistent_measurements(damage):
    data, manifest = fixture()
    methods = {r["method"]: r for r in data["runs"]}
    if damage == "tag":
        manifest["sample"][0][1] = "other"
    elif damage == "timing":
        methods["A"]["ns"] = 15
    elif damage == "rank":
        methods["R"]["queue"].reverse()
    elif damage == "open":
        methods["T"]["rows"][0][9] = 1
    elif damage == "skip":
        next(r for r in methods["R"]["rows"] if not r[4])[1] = "health"
    elif damage == "count":
        methods["P"]["rows"][0][4] = 2
    elif damage == "version":
        data["model"] = "wrong"
    elif damage == "primary":
        methods["F"]["rows"][0][8] = .49
    elif damage == "pass":
        methods["L"]["failure"] = "Exception"
    elif damage == "control":
        data["runs"].pop()
    elif damage == "gaps":
        methods["P"]["rows"][0][10] = []
    elif damage == "order":
        methods["A"]["rows"].reverse()
    elif damage == "tied":
        row = next(r for r in methods["P"]["rows"] if len(r[10]) > 1)
        row[9] = next(r[4][1][0] for r in manifest["sample"] if r[0] == row[0])
    with pytest.raises(ValueError):
        audit(data, manifest)

def test_paired_summary_counts_reads_and_charges_fit_separately():
    from trials.evidence_scores import summarize

    data, manifest = fixture()
    report = summarize(data, manifest)
    methods = report["inputs"]["methods"]
    n = sum(r[0] % 2 for r in manifest["sample"])
    assert methods["P"]["reads"] == methods["L"]["reads"] == N
    assert methods["T"]["fit_s"] == methods["L"]["fit_s"] == 0
    assert methods["A"]["reads"] == methods["F"]["reads"] == n
    assert methods["R"]["calls"] == n and methods["A"]["calls"] == N
    assert methods["R"]["fit_s"] == 2 * methods["F"]["fit_s"]
    assert report["evidence"]["P"]["live_replay_differences"] == []
    assert report["contrasts"]["A-L"]["paired95_pp"] == [0, 0]
    assert report["contrasts"]["A-L"]["human_saved_s"] == 0
    assert report["same_input"]["unstable"] == []
    assert report["reread"]["budgets"]["review"]["P"]["jev"]["calls"] == N+16
    assert report["reread"]["budgets"]["selective"]["reads"] == n


def test_evidence_is_good_only_if_it_changes_a_wrong_answer_for_the_better():
    from trials.evidence_scores import reading, compare_choices
    from types import SimpleNamespace

    labels = dict.fromkeys(range(5), "health")
    def cases(good):
        return {i: SimpleNamespace(choice="health" if i in good else "business") for i in labels}
    before, after = cases({1, 3, 4}), cases({0, 2, 4})
    result = reading({0, 1, 4}, before, after, labels)
    assert result["recovered"] == [0] and result["introduced"] == [1]
    assert result["forgone"] == [2] and result["avoided"] == [3]
    assert result["ideal_correct"] == 5
    paired = compare_choices(after, before, labels)
    assert paired["gains"] == [0, 2] and paired["losses"] == [1, 3]
    assert paired["change_pp"] == 0
