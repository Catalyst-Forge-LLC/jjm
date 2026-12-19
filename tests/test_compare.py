"""Paired metrics, regression checks on real frozen scores and input boundaries."""
import csv
import json
from pathlib import Path

import pytest

from conftest import ROOT
from jjm import errors
from jjm.cli import build_parser, main
from jjm.compare import summary
from jjm.report import analyze, render
from trials.paired import dataset, merge

A = ["--model", "A", "pred_a", "gap_a"]
B = ["--model", "B", "pred_b", "gap_b"]
C = ["--model", "C", "pred_c", "gap_c"]
HEADER = "case_text,actual,pred_a,gap_a,pred_b,gap_b,pred_c,gap_c,domain\n"
ITEMS = ("keep private,z,z,0.3,x,0.2,x,0.5,x\n"
         "another,z,x,0.3,z,0.1,x,0.5,y\n"
         "three,z,y,0.2,x,0.3,x,0.5,y\n"
         "four,z,y,0.1,y,0.4,y,0.5,x\n"
         "five,z,z,1,z,0.5,y,0.5,y\n")


def inspect_data(tmp_path, *extra, items=ITEMS):
    path = tmp_path / "cases.csv"
    path.write_text(HEADER+items, encoding="utf-8")
    return analyze(build_parser().parse_args(["report", str(path), *extra]))


def test_pair_counts_and_asymmetric_ties(tmp_path):
    data = inspect_data(tmp_path, *A, *B, *C, "--review-percent", "60", "--slice", "domain")
    result = summary(data)
    assert result["pairs"][0] == {
        "a": "A", "b": "B", "both_correct": 1, "a_only": 1, "b_only": 1,
        "both_wrong": 2, "disagreements": 3, "same_error": 1}
    assert len(result["pairs"]) == 3
    assert [m["review"] for m in result["models"]] == [2, 3, 0]
    assert [m["errors_in_review"] for m in result["models"]] == [2, 2, 0]
    assert data["models"][0]["order"] == [3, 2, 0, 1, 4]
    assert data["rows"][0] == [2, "z", "x"]
    assert "keep private" not in render(data)
    assert "keep private" not in json.dumps(result)
    for m in data["models"]:
        assert len(m["curve"]) == 101
        assert m["curve"][0]["remaining_errors"] == m["errors"]
        assert m["curve"][100]["remaining_errors"] == 0


def test_swapping_models_and_hiding_answers_cannot_change_rank(tmp_path):
    fwd = inspect_data(tmp_path, *A, *B, items=ITEMS.splitlines()[0])
    rev = inspect_data(tmp_path, *B, *A, items=ITEMS.splitlines()[0])
    assert summary(fwd)["pairs"][0]["a_only"] == summary(rev)["pairs"][0]["b_only"] == 1
    one = inspect_data(tmp_path, *A, *B)
    two = inspect_data(tmp_path, *A, *B, items=ITEMS.replace(",z,", ",changed,", 1))
    assert [m["order"] for m in one["models"]] == [m["order"] for m in two["models"]]


@pytest.mark.parametrize("opts", [
    A, A+A, A+["--model", "a ", "pred_b", "gap_b"], A+B+["--time", "date"],
    A+B+["--prediction", "pred_c", "--margin", "gap_c"], A+B+["--slice", "actual"],
    A+B+["--text", "pred_a"], A+["--model", "Z", "pred_b", " "],
    A+["--model", "Other", "pred_b", "missing"], ["--slice", "domain"]])
def test_require_unambiguous_distinct_columns(tmp_path, opts):
    with pytest.raises(errors.RequestError):
        inspect_data(tmp_path, *opts)


@pytest.mark.parametrize("v", ["", "NaN", "inf", "-1", "1.1", "oops"])
def test_bad_score_never_drops_a_difficult_case(tmp_path, v):
    with pytest.raises(errors.RequestError, match="Line 2"):
        inspect_data(tmp_path, *A, *B, items=ITEMS.replace("0.2", v, 1))


def test_safe_embedding(tmp_path):
    marker = "</script><b>test</b>"
    data = inspect_data(tmp_path, *A, *B, "--include-text", "--text", "case_text",
                        "--slice", "domain", items=ITEMS.replace("another", marker))
    html = render(data)
    assert marker not in html
    assert json.loads(html.split('id="data">')[1].split("</script>")[0])["rows"][1][-1] == marker


def test_paired_artifacts_and_cli(tmp_path, capsys):
    cases, fingerprint = dataset()
    assert fingerprint == "13213615855426869e580e1d1831f6f254c28dd4aee16b258af534a7cb9bffc4"
    scores = tmp_path / "scores.csv"
    merge(ROOT / "trials/paired-results", scores)
    assert scores.read_text(encoding="utf8") == (ROOT / "examples/paired.csv").read_text(encoding="utf8")
    assert main(["report", str(scores), "--model", "plain", "plain", "plain_gap",
                 "--model", "jev", "jev", "jev_gap", "--model", "default", "local", "local_gap",
                 "--slice", "topic", "--include-text"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert Path(result["report"]).is_file()
    assert [m["errors"] for m in result["models"]] == [10, 2, 16]
    assert [m["remaining_errors"] for m in result["models"]] == [5, 0, 10]
    assert result["pairs"][0]["both_wrong"] == 1
    assert len(cases) == result["scored"] == 90


def test_verifier_is_independent_and_omits_messages_by_default(tmp_path):
    data = inspect_data(tmp_path, *A, *B, "--check-answer", "pred_c")
    assert data["checks"] == ["x", "x", "x", "y", "y"]
    assert "keep private" not in render(data)
    assert "checks" not in inspect_data(tmp_path, *A, *B)
    for col in ("actual", "pred_a", "gap_b", "missing"):
        with pytest.raises(errors.RequestError):
            inspect_data(tmp_path, *A, *B, "--check-answer", col)
    with pytest.raises(errors.RequestError):
        inspect_data(tmp_path, "--check-answer", "pred_c")


def test_log_replay_matches_the_frozen_keys():
    from jjm.facts import verify_facts

    cases = [json.loads(line) for line in (ROOT / "trials/log-cases.jsonl").read_text().splitlines()]
    with (ROOT / "examples/log-comparison.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    for row, case in zip(rows, cases, strict=True):
        assert row["label"] == case["label"]
        assert row["message"].startswith(f'{case["id"]} / {case["record"]} Claim: {case["claim"]} ')
        check = verify_facts({"content": case["record"], "evidence": []}, case["claim"])
        assert row["verifier"] == check["selected"]
    assert len(rows) == 24
    assert [sum(r[k] == r["label"] for r in rows) for k in ("default", "plain", "jev")] == [15, 16, 19]
    assert sum(r["default"] != r["label"] == r["jev"] for r in rows) == 7
    assert sum(r["default"] == r["label"] != r["jev"] for r in rows) == 3
    for peer, rule, counts in [(False, False, (0, 5)), (True, False, (8, 2)),
                               (False, True, (5, 0)), (True, True, (10, 0))]:
        passed = [r for r in rows if (not peer or r["jev"] == r["plain"])
                  and (not rule or r["jev"] == r["verifier"])]
        assert (24 - len(passed), sum(r["jev"] != r["label"] for r in passed)) == counts


def test_example_log_html_is_current():
    from trials.log_report import build, report_data

    data = report_data()
    assert [m["name"] for m in data["models"]] == ["AutoTrust JEV", "Qwen3-4B"]
    assert data["baseline"] == 1
    assert [m["errors"] for m in data["models"]] == [5, 9]
    direct = data["control"]
    assert direct["correct"] == 21 and direct["changed"] == ["log-11", "log-19"]
    changed = [r for r in direct["rows"] if r["id"] in direct["changed"]]
    assert all(r["raw"]["selected"] == r["label"] == "contradicted" and
               r["matched"]["selected"] == "not_observable" for r in changed)
    assert build() == (ROOT / "site/static/log-checks.html").read_text(encoding="utf8")


def test_control_rejects_unmatched_inputs_and_margins():
    from trials.log_report import controls, report_data

    data = report_data()
    saved = data["control"]
    with pytest.raises(ValueError, match="Model or cases changed"):
        controls(data, {**saved, "digest": "0" * 64})
    with pytest.raises(ValueError, match="case order"):
        controls(data, {**saved, "rows": saved["rows"][::-1]})
    data["models"][0]["results"][0] = ("not_observable", 0.0)
    with pytest.raises(ValueError, match="identical-input"):
        controls(data, saved)


def test_incident_trial_keeps_the_same_verdicts_and_measures_escaped_errors():
    from trials import incident

    saved = json.loads(incident.SAVED.read_bytes())
    queues = incident.summarize(saved)
    rows = saved["rows"]
    cases = incident.cases()
    assert len(rows) == 36
    for topic in ("time", "quantity", "note"):
        for label in ("supported", "contradicted", "not_observable"):
            assert sum(c["topic"] == topic and c["label"] == label for c in cases) == 4
    assert all(r["raw"]["selected"] == r["jjm"]["selected"] for r in rows)
    assert all((r["check"] is None) == (c["topic"] == "note") for c, r in zip(cases, rows))
    assert queues["direct"]["wrong"] == [f"incident-{i:02}" for i in (3, 6, 11, 13, 14, 20, 21)]
    assert queues["direct"]["escaped"] == [f"incident-{i:02}" for i in (3, 6, 13, 14)]
    assert set(queues["jjm"]["held"]) == {r["id"] for r in rows if r["gate"] == "hold"}
    assert queues["directRules"]["held"] and set(queues["directRules"]["held"]) == set(queues["jjm"]["held"])
    assert {k: (len(q["held"]), len(q["escaped"])) for k, q in queues.items()} == {
        "direct": (7, 4), "jjm": (7, 0), "matched": (7, 4), "top": (7, 4),
        "directRules": (7, 0), "sixDirect": (6, 4), "sixJJM": (6, 1),
    }
    rows[0]["gate"] = "hold"
    with pytest.raises(ValueError, match="does not replay"):
        incident.summarize(saved)


def test_report_context_is_optional_and_rendered_as_text(tmp_path):
    marker = "</script><b>explain</b>"
    data = inspect_data(tmp_path, *A, *B, "--check-answer", "pred_c", "--check-context", marker)
    assert marker == data["checkContext"]
    assert marker not in render(data)
    assert "checkContext" not in inspect_data(tmp_path, *A, *B)
    with pytest.raises(errors.RequestError, match="--check-answer"):
        inspect_data(tmp_path, *A, *B, "--check-context", "No rule supplied")


def test_jjm_baseline_requires_a_distinct_saved_configuration(tmp_path):
    data = inspect_data(tmp_path, *A, *B, "--check-answer", "pred_c", "--jjm-baseline", "pred_b")
    assert data["baseline"] == 1
    assert "baseline" not in inspect_data(tmp_path, *A, *B, "--check-answer", "pred_c")
    for key in ("pred_a", "gap_b", "actual", "missing"):
        with pytest.raises(errors.RequestError, match="--jjm-baseline"):
            inspect_data(tmp_path, *A, *B, "--check-answer", "pred_c", "--jjm-baseline", key)
    with pytest.raises(errors.RequestError, match="--jjm-baseline"):
        inspect_data(tmp_path, *A, *B, "--jjm-baseline", "pred_b")
