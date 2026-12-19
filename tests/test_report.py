"""Exercise the offline report, including its score-only path without sklearn."""
import csv
import json
from datetime import datetime
from pathlib import Path

import pytest

from conftest import ROOT
from jjm import errors
from jjm.cli import build_parser, main
from jjm.report import Row, _prepare, _splits, analyze, render

AUDIT = ["--prediction", "pred", "--margin", "score"]
SAVED = "message,label,pred,score\nprivate,alpha,beta,0.3\n"


def inspect_csv(tmp_path, csv_text, *options):
    path = tmp_path / "input.csv"
    path.write_text(csv_text, encoding="utf-8")
    return analyze(build_parser().parse_args(["report", str(path), *options]))


def test_half_smallest_mixed_correctness(tmp_path):
    csv_text = "message,label,pred,score\na,0,0,0.10\nb,1,0,0.20\nc,1,1,0.30\nd,0,1,0.40\n"
    data = inspect_csv(tmp_path, csv_text, "--prediction", "pred", "--margin", "score")
    rows = data["rows"]
    assert len(rows) == 4
    assert rows[0][3] == 0.10
    assert rows[1][3] == 0.20
    assert rows[0][1] == 0 and rows[0][2] == 0
    assert rows[1][1] == 1 and rows[1][2] == 0
    curve = data["curve"]
    assert curve[50]["review"] == 2
    assert curve[50]["errors_in_review"] == 1


def test_tied_scores_underfill(tmp_path):
    csv_text = "message,label,pred,score\na,0,0,0.50\nb,1,0,0.50\nc,1,1,0.50\nd,0,1,0.50\n"
    data = inspect_csv(tmp_path, csv_text, "--prediction", "pred", "--margin", "score")
    rows = data["rows"]
    assert len(rows) == 4
    assert all(r[3] == 0.50 for r in rows)
    curve = data["curve"]
    assert curve[50]["review"] == 0


@pytest.mark.parametrize("score", ["nan", "inf", "", "1.1"])
def test_bad_score_values(tmp_path, score):
    csv_text = f"message,label,pred,score\na,0,0,{score}\nb,1,0,0.20\n"
    with pytest.raises(errors.RequestError):
        inspect_csv(tmp_path, csv_text, "--prediction", "pred", "--margin", "score")


def test_quoted_multiline_line_numbers(tmp_path):
    csv_text = 'message,label,pred,score\n"a\nb",0,0,0.10\nc,1,1,0.20\n'
    data = inspect_csv(tmp_path, csv_text, "--prediction", "pred", "--margin", "score")
    rows = data["rows"]
    assert len(rows) == 2
    assert rows[0][0] == 2
    assert rows[1][0] == 4


def test_no_text_included_by_default(tmp_path):
    csv_text = "message,label,pred,score\nhello,0,0,0.10\nworld,1,1,0.20\n"
    data = inspect_csv(tmp_path, csv_text, "--prediction", "pred", "--margin", "score")
    rows = data["rows"]
    assert "hello" not in render(data)
    for row in rows:
        assert not isinstance(row[3], str)
        assert len(row) == 4


def test_html_escapes_data_and_omits_unselected_fields(tmp_path):
    message = "</script><strong>unsafe & 東京</strong>"
    data = inspect_csv(tmp_path, f"message;label;pred;score;id\n{message};a;b;0.1;private-id",
                       *AUDIT, "--include-text", "--title", message)
    page = render(data)
    assert message not in page and "private-id" not in page
    embedded = json.loads(page.split('id="data">')[1].split("</script>")[0])
    assert embedded["rows"][0][4] == message == embedded["title"]
    assert "default-src 'none'" in page and "connect-src 'none'" in page


@pytest.mark.parametrize("text,options", [
    ("", []),
    ("text,label\n", []),
    ("text,team,label\na,a,a", []),
    ("message,Message,label\na,a,b", []),
    ("message,label\na,b", ["--text", "label"]),
    ("message,label\na,", []),
    ("message,label\na,b,extra", []),
    ("message,label\n\"broken,b", []),
    ("message,label\na,b", ["--review-percent", "101"]),
    (SAVED, ["--prediction", "pred"]),
    (SAVED, [*AUDIT, "--time", "timestamp"]),
    (SAVED, [*AUDIT, "--text", "  "]),
    ("message,label,day\na,b,later", ["--time", "day"]),
])
def test_bad_input(tmp_path, text, options):
    with pytest.raises(errors.RequestError):
        inspect_csv(tmp_path, text, *options)


def test_cli_no_overwrite_and_no_messages(tmp_path, capsys):
    path = tmp_path / "saved.csv"
    path.write_text("\ufeff" + SAVED, encoding="utf-8")
    args = ["report", str(path), *AUDIT]
    for name in ("saved.jjm.html", "saved.jjm-2.html"):
        assert main(args) == 0
        out = json.loads(capsys.readouterr().out)
        artifact = Path(out["report"])
        assert artifact.name == name
        assert "private" not in artifact.read_text(encoding="utf-8")
        assert out["scored"] == out["errors"] == 1
    assert main(args + ["--output", str(path)]) == 2
    assert main(args + ["--output", str(artifact)]) == 2
    assert path.read_text(encoding="utf-8-sig") == SAVED


def test_explicit_columns_and_quoted_headers(tmp_path):
    data = inspect_csv(tmp_path, '"description, short",result,pred,score\nok,z,z,.7\n',
                       *AUDIT, "--label", "result", "--text", "description, short", "--include-text")
    assert data["rows"][0][-1] == "ok" and data["curve"][0]["remaining_accuracy"] == 1
    assert data["curve"][100]["remaining_accuracy"] is None


def test_linked_duplicates_cannot_bridge_groups():
    rows = [Row(i, text, actual, group, None) for i, (text, actual, group) in enumerate([
        ("Copy", "a", "one"), ("copy ", "a", "two"), ("invoice 7", "a", "two"),
        ("invoice 89", "a", "three"), ("xyz", "b", "four"), ("abc", "b", "five"),
        ("abcd", "b", "six")])]
    notes = []
    unique, keys = _prepare(rows, notes)
    assert len(unique) == 6 and keys[0] == keys[1] == keys[2]
    assert "duplicate" in notes[0]
    rows[1].actual = "b"
    with pytest.raises(errors.RequestError, match="different labels"):
        _prepare(rows, [])


def test_chronological_groups_never_leak(tmp_path):
    pytest.importorskip("sklearn")
    text = "message,team,customer,created\n" + "".join(
        f"unique{chr(97+i)} request,team{i%2},client{i%8},2026-01-{i+1:02d}\n" for i in range(10))
    data = inspect_csv(tmp_path, text, "--group", "customer", "--time", "created")
    assert data["details"]["training_rows"] == [6]
    assert {r[0] for r in data["rows"]} == {10, 11}
    assert any("Excluded 2" in note for note in data["notes"])
    with pytest.raises(errors.RequestError, match="Timestamp ties"):
        _splits([Row(i, "t", "a", "", datetime(2020, 1, 1)) for i in range(5)], list(range(5)), [])


def test_group_isolation():
    pytest.importorskip("sklearn")
    rows = [Row(i, str(i), str(i%2), "", None) for i in range(20)]
    groups = [i//2 for i in range(20)]
    splits, _ = _splits(rows, groups, [])
    seen = []
    for train, test in splits:
        assert {groups[i] for i in train}.isdisjoint(groups[i] for i in test)
        seen.extend(test)
    assert sorted(seen) == list(range(20))


def test_demo_cli_and_repeatability(tmp_path, capsys):
    pytest.importorskip("sklearn")
    path = tmp_path / "demo.html"
    args = ["report", str(ROOT / "examples/bike-shop.csv"), "-o", str(path), "--include-text"]
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["scored"] == 192 and report["review"] == 19
    assert report["errors"] == report["errors_in_review"] + report["remaining_errors"]
    data = analyze(build_parser().parse_args(args))
    assert len({r[0] for r in data["rows"]}) == 192
    assert render(data) == path.read_text(encoding="utf-8")


def test_reproduce_banking77_counts_at_every_budget(tmp_path):
    src = ROOT / "trials/routing/results/tfidf-backend-20261015/predictions.jsonl"
    path = tmp_path / "historical.csv"
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["actual", "pred", "score"])
        for line in src.read_text().splitlines():
            case = json.loads(line)
            first, second = sorted(case["weights"], reverse=True)[:2]
            writer.writerow([case["expected"], case["selected"], first - second])
    data = analyze(build_parser().parse_args(["report", str(path), *AUDIT]))
    expected = json.loads((ROOT / "site/static/review-curve.json").read_text())["curve"]
    assert len(data["curve"]) == len(expected) == 101
    for actual, point in zip(data["curve"], expected):
        for key, value in actual.items():
            assert value == point[key]
