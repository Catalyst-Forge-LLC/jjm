"""No model or live endpoint is needed to exercise the Wikinews audit."""
import csv
import io

import pytest

from trials.wiki_data import OPTIONS, PLAN, SIZE, fingerprint, ordering
from trials.wiki_scores import analyze, audit, comparison_csv, nearest_rank


@pytest.fixture
def evidence():
    topics = list(OPTIONS)
    test = [[1000 + i, topics[i % 4], "2015-02-03", fingerprint(i)] for i in range(SIZE)]
    manifest = dict(plan=PLAN, test=test, majority=topics[0], train_counts=dict.fromkeys(topics, 100))
    data = dict(manifest=fingerprint(manifest), fit_ns=10**9, fitted=320, runs=[])
    misses = {"S": {2, 3, 4}, "R": {2, 6}, "H": {0, 1, 6}, "D": {3}, "J": {0, 1, 6}}
    for number, methods in enumerate(PLAN["methods"]):
        for method in methods:
            rows = []
            for i in ordering(number):
                uid, expected, _, _ = test[i]
                referred = i in (3, 4, 6)
                calls = int(referred) if method == "R" else int(method != "S")
                score = (0.69 if referred else 0.70) if method in "SR" else None
                choice = topics[(i + 1) % 4] if i in misses[method] else expected
                if method == "R" and number == 1 and i == 6:
                    choice = expected  # The live referral differs from the direct rendered answer.
                rows.append([uid, choice, calls, score, (i + 1) * 1000])
            ns = (2 if method == "H" else 1) * 10**9 + number
            data["runs"].append(dict(round=number, method=method, ns=ns, rows=rows))
    return data, manifest


def test_csv_keeps_all_passes_and_joins_on_source_id(evidence):
    rows = list(csv.DictReader(io.StringIO(comparison_csv(*evidence))))
    assert len(rows) == SIZE
    assert [int(row["archive_row"]) for row in rows] == list(range(1000, 1000+SIZE))
    row = rows[6]
    assert row["routed_1"] == row["routed_3"] != row["routed_2"]
    assert row["referred_2"] == "yes" and rows[0]["referred_2"] == "no"
    assert row["direct_rendered_1"] == row["jjm_all"] != row["direct_raw"]
    assert not {"title", "text", "state"} & row.keys()


def test_audit_pairs_by_story_and_keeps_repeats_separate(evidence):
    report = analyze(*evidence)
    primary = report["primary"]
    assert (primary["fixes"], primary["regressions"]) == (2, 1)
    assert primary["R_minus_H_pp"] == pytest.approx(100 / SIZE)
    assert primary["median_H_minus_R_s"] == pytest.approx(1)
    assert primary["paired_95_pp"][0] < 0 < primary["paired_95_pp"][1]
    route = report["methods"]["R"]
    assert route["calls"] == [3, 3, 3]
    assert route["varied"] == dict(choice=1, score=0, calls=0)
    assert route["errors"] == [2, 1, 2]
    assert route["pooled_p95_ms"] == 0.228
    assert nearest_rank(list(range(1, 21)), .95) == 19
    first, second, third = report["rounds"]
    assert first["differing_ids"]["R_vs_H_fixes"] == [1000, 1001]
    assert first["differing_ids"]["R_vs_H_regressions"] == [1002]
    assert first["random_H"] == third["random_H"]
    assert first["random_H"]["calls"] == 3
    assert first["all"]["correct"]["replay_D"] == SIZE - 2
    assert first["all"]["correct"]["majority"] == SIZE // 4
    assert first["groups"]["technology"]["n"] == SIZE // 4
    assert first["groups"]["non_technology"]["n"] == SIZE * 3 // 4
    assert first["groups"]["kept"]["n"] == SIZE - 3
    assert first["groups"]["referred"]["correct"]["R"] == 2
    assert first["R_vs"]["replay_H"]["changed"] == 0
    assert second["R_vs"]["replay_H"]["fixes"] == 1
    assert second["differing_ids"]["referred_R_vs_H"] == [1006]


@pytest.mark.parametrize("method,column,value", [
    ("R", 0, -1), ("H", 1, "other"), ("S", 2, 1), ("D", 2, 0), ("J", 2, True),
    ("R", 3, None), ("H", 3, 0.7), ("S", 3, float("nan")), ("R", 4, 0),
])
def test_rejects_impossible_rows(evidence, method, column, value):
    data, manifest = evidence
    run = next(r for r in data["runs"] if r["method"] == method)
    run["rows"][0][column] = value
    with pytest.raises(ValueError):
        audit(data, manifest)


def test_failed_final_guard_invalidates_even_a_complete_run(evidence):
    data, manifest = evidence
    data["runs"][-1]["failure"] = "RuntimeError"
    with pytest.raises(ValueError, match="Failed pass"):
        audit(data, manifest)


def test_rejects_inconsistent_cutoff_coverage_order_and_manifest(evidence):
    data, manifest = evidence
    route = next(r for r in data["runs"] if r["method"] == "R")
    for score in (0.69, 0.70):
        row = next(r for r in route["rows"] if r[3] == score)
        row[2] = 1 - row[2]
        with pytest.raises(ValueError, match="strict cutoff"):
            audit(data, manifest)
        row[2] = 1 - row[2]
    route["rows"].reverse()
    with pytest.raises(ValueError, match="order"):
        audit(data, manifest)
    route["rows"].pop()
    with pytest.raises(ValueError, match="Incomplete"):
        audit(data, manifest)
    data["runs"].pop()
    with pytest.raises(ValueError, match="passes"):
        audit(data, manifest)
    manifest["test"][0][1] = "health"
    with pytest.raises(ValueError, match="Manifest"):
        audit(data, manifest)
