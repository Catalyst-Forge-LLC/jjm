"""Offline replay must respect policy, keep labels out of inputs and report whole ties."""
import json
from pathlib import Path

import pytest

from conftest import ROOT, load_json
from jjm import errors
from jjm.cli import main
from jjm.profiles import load_profiles
from jjm.replay import replay, review_curve

DEMO = ROOT / "examples/tfidf"


def row(label="billing"):
    return json.dumps({"state": {"content": "private ticket", "observed_at": "2026-10-09T15:00:00Z"},
                       "label": label}).encode()


def test_review_capacity_ties_and_label_independence():
    sample = [(0.4, False), (0.1, True), (0.2, True), (0.2, False)]
    curve = review_curve(sample, [50, 0, 25, 75, 100, 25])
    assert [p["review"] for p in curve] == [0, 1, 1, 3, 4]
    assert [p["errors_in_review"] for p in curve] == [0, 1, 1, 2, 2]
    assert curve[2]["remaining_accuracy"] == pytest.approx(2/3)
    assert curve[2]["random_expected_errors_in_review"] == 0.5
    assert curve[-1]["remaining_accuracy"] is None
    assert curve[0]["candidate_min_margin"] is curve[-1]["candidate_min_margin"] is None
    flipped = review_curve([(m, not w) for m, w in sample[::-1]], [50])[0]
    assert 0.1 < curve[2]["candidate_min_margin"] == flipped["candidate_min_margin"] < 0.2
    assert review_curve([(0.1, True), (0.1 + 1e-12, False)], [50])[0]["candidate_min_margin"] is None


@pytest.mark.parametrize("bad", [[], [-1], [101], [2.5], [False], [10, "10"]])
def test_invalid_budget(bad):
    with pytest.raises(errors.RequestError):
        review_curve([], bad)


def test_validate_before_running_backend(monkeypatch):
    template = load_json(DEMO / "request.json")
    profiles = load_profiles(str(DEMO / "profile.json"))
    monkeypatch.setattr("jjm.replay.evaluate", lambda *_: pytest.fail("unexpected inference"))
    for rows in ([], [row(), row("unknown")], [b"{}"], [b'{"state":{"content":"x"},"label":"billing"}']):
        with pytest.raises(errors.RequestError):
            replay(template, rows, profiles, [10])
    with pytest.raises(errors.RequestError):
        replay({**template, "profile_id": "synthetic"}, [row()], profiles, [10])
    with pytest.raises(errors.RequestError):
        replay({**template, "criteria": template["criteria"] * 2}, [row()], profiles, [10])


def test_existing_gates_are_never_released(monkeypatch):
    template = load_json(DEMO / "request.json")
    template["state"]["evidence"] = [{"id": "never copy"}]
    profiles = load_profiles(str(DEMO / "profile.json"))
    cases = iter([("pass", "billing"), ("hold", None), ("reject", None), ("hold", "technical")])

    def score(request, _):
        assert "label" not in request
        assert request["state"]["evidence"] == []
        assert request["state"]["content"] == "private ticket"
        assert request["state"]["id"].startswith("row-")
        gate, selected = next(cases)
        return {"results": [{"acceptance": {"status": gate, "reason_codes": [] if gate == "pass" else ["X"]},
                             "prediction": {"margin": 0.2, "selected": selected} if selected else None,
                             "provenance": {"effective_config_digest": "e", "policy_digest": "p",
                                            "criterion_digest": "c", "diagnostics": {"artifact_id": "one"}}}]}

    monkeypatch.setattr("jjm.replay.evaluate", score)
    report = replay(template, [row()] * 4, profiles, [100])
    assert report["gates"] == {"pass": 1, "hold": 2, "reject": 1}
    assert report["scored_holds"] == report["errors_among_scored_holds"] == 1
    assert report["reasons"] == {"X": 3}
    assert report["curve"][0]["review"] == 1
    assert report["errors_among_passes"] == 0
    assert "private ticket" not in json.dumps(report)


def test_replay_cli_real_tfidf(tmp_path: Path, capsys):
    pytest.importorskip("sklearn")
    config = load_json(DEMO / "profile.json")
    config["profiles"][0]["artifacts"] = str(tmp_path / "heads")
    path = tmp_path / "profiles.json"
    path.write_text(json.dumps(config))
    args = ["--profiles", str(path)]
    demo = args + ["replay", "--request", str(DEMO / "request.json"), "--examples", str(DEMO / "replay.jsonl")]
    assert main(demo) == 3
    failed = json.loads(capsys.readouterr().out)
    assert failed["curve"] == [] and failed["gates"]["hold"] == 10
    assert main(args + ["fit", "--profile", "route-text", "--criterion", str(DEMO / "criterion.json"),
                        "--examples", str(DEMO / "examples.jsonl"), "--promote"]) == 0
    capsys.readouterr()
    assert main(demo + ["--curve"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["rows"] == report["gates"]["pass"] == 10
    assert report["artifact_id"] and len(report["curve"]) == 101
    assert main(demo) == 0
    assert json.loads(capsys.readouterr().out)["curve"] == [report["curve"][10]]
    assert main(demo + ["--review-percent", "101"]) == 2

    assert "error" in json.loads(capsys.readouterr().out)
    queued = args + ["queue", *demo[3:]]
    assert main(queued) == 0
    selected = json.loads(capsys.readouterr().out)
    assert selected["review"] == len(selected["review_lines"]) == 1
    assert selected["hold_lines"] == selected["reject_lines"] == []
    assert "errors_among_passes" not in selected
    unlabeled = tmp_path / "incoming.jsonl"
    # Preserve actual file line numbers, even with blank lines.
    lines = (DEMO / "replay.jsonl").read_text().splitlines()
    unlabeled.write_text("\n" + "\n".join(json.dumps({"state": json.loads(line)["state"]}) for line in lines))
    assert main([*queued[:-1], str(unlabeled)]) == 0
    incoming = json.loads(capsys.readouterr().out)
    assert incoming["review_lines"] == [selected["review_lines"][0] + 1]


def test_queue_excludes_holds_rejects_and_unsplittable_ties(monkeypatch):
    from jjm.replay import queue

    template = load_json(DEMO / "request.json")
    profiles = load_profiles(str(DEMO / "profile.json"))
    cases = iter([("hold", 0.01), ("pass", 0.3), ("reject", None), ("pass", 0.2), ("pass", 0.3)])

    def score(request, _):
        status, margin = next(cases)
        return {"results": [{"acceptance": {"status": status, "reason_codes": []},
                             "prediction": {"margin": margin, "selected": "billing"} if margin else None,
                             "provenance": {"effective_config_digest": "e", "policy_digest": "p",
                                            "criterion_digest": "c", "diagnostics": {"artifact_id": "one"}}}]}

    monkeypatch.setattr("jjm.replay.evaluate", score)
    report = queue(template, [row("unused")] * 5, profiles, 70)
    assert report["hold_lines"] == [1]
    assert report["reject_lines"] == [3]
    assert report["review_lines"] == [4]
    assert "private ticket" not in json.dumps(report)


@pytest.mark.parametrize("changed", ["artifact_id", "effective_config_digest", "policy_digest"])
def test_refuse_mixed_runs(monkeypatch, changed):
    template = load_json(DEMO / "request.json")
    profiles = load_profiles(str(DEMO / "profile.json"))
    ids = iter(["a", "b"])

    def score(request, _):
        provenance = {"effective_config_digest": "e", "policy_digest": "p",
                      "criterion_digest": "c", "diagnostics": {"artifact_id": "one"}}
        target = provenance["diagnostics"] if changed == "artifact_id" else provenance
        target[changed] = next(ids)
        return {"results": [{"acceptance": {"status": "pass", "reason_codes": []},
                             "prediction": {"margin": 0.2, "selected": "billing"},
                             "provenance": provenance}]}

    monkeypatch.setattr("jjm.replay.evaluate", score)
    with pytest.raises(errors.RequestError, match="changed"):
        replay(template, [row(), row()], profiles, [50])
