"""Boundary tests for the public incident experiment. No feeds, model weights or network needed."""
import json

import pytest

from trials.status_data import OPTIONS, split
from trials.status_scores import STRESS, analyze, interval, order, read_rows, study


def test_whole_incident_split_excludes_edits_and_repeated_bodies():
    early, late = "2026-12-11T23:59:59Z", "2026-12-11T19:00:00-05:00"

    def entry(key, message, stamp, edit=None):
        return dict(id=key, created_at=stamp, incident_updates=[
            dict(id=key+"-update", body=message, incident_id=key, status="investigating",
                 created_at=stamp, updated_at=edit or stamp)])

    feeds = {"A": {"incidents": [entry("1", "Case A", early), entry("2", "problem", early, late)]},
             "B": {"incidents": [entry("3", "case  a", late), entry("4", "Case B", late),
                                 entry("5", " ", late)]}}
    train, test, stats = split(feeds)
    assert [r["incident"] for r in train] == ["1"]
    assert [r["incident"] for r in test] == ["4"]
    assert stats == dict(incidents=5, updates=5, overlaps=1, empty=1, repeats=1)


def test_queue_budget_and_rank_ignore_labels():
    a, b, c = [0.9, 0.1, 0, 0], [0.1, 0.9, 0, 0], [0.6, 0.4, 0, 0]
    items = [dict(raw=p, jjm=p, cpu=q, label="identified", provider="G", incident=i,
                  gate="hold" if p != q else "pass") for i, (p, q) in enumerate(
                      [(c, c), (a, b), (c, c), (a, a), (a, a)])]
    assert order(items, "raw") == [0, 2, 1, 3, 4]
    assert order(items, "jjm", peer=True) == [1, 0, 2, 3, 4]
    changed = [{**r, "label": "investigating"} for r in items]
    assert order(changed, "jjm", peer=True) == order(items, "jjm", peer=True)
    assert analyze(items)["decisions"]["jjm70"] == {"correct": 1, "calls": 2}
    for row in changed:
        row.update(cpu=row["jjm"], gate="pass")
    assert analyze(changed)["queues"]["direct"]["reviews"] == 0
    assert interval(changed, draws=40) == [0, 0]


def test_complete_public_run_has_no_text_and_gates_replay(tmp_path):
    rows = read_rows()
    assert len(rows) == 253 and all("body" not in r for r in rows)
    groups = study(rows)
    assert [groups[k]["total"] for k in ("Twilio", "other")] == [208, 45]
    assert groups["all"]["incidents"] == 64
    for group in groups.values():
        q = group["queues"]
        assert q["jjm"]["reviews"] == q["direct"]["reviews"]
        assert q["fixedJJM"]["reviews"] == q["fixedDirect"]["reviews"] == group["total"] // 5
        for policy in q.values():
            assert policy["caught"] + policy["escaped"] == policy["errors"]
            assert policy["unnecessary"] + policy["caught"] == policy["reviews"]
    path = tmp_path / "edited.jsonl"
    changed = [{k: v for k, v in r.items() if k not in ('keyword', 'phaseWords')} for r in rows]
    changed[0]["gate"] = "invalid"
    path.write_text("".join(json.dumps(r)+"\n" for r in changed))
    with pytest.raises(ValueError, match="did not replay"):
        read_rows(path)


def test_fixed_protocol_results():
    records = read_rows()
    assert set(r["label"] for r in records) == set(OPTIONS)
    result = analyze(records)
    # Pin the measured pooled counts used in the report.
    assert result["queues"]["direct"]["escaped"] == result["queues"]["jjm"]["escaped"] == 2
    assert result["queues"]["jjm"]["reviews"] == 31
    assert result["decisions"]["raw"] == {"correct": 244, "calls": 253}
    assert result["decisions"]["jjm70"] == {"correct": 244, "calls": 58}
    assert result["decisions"]["keyword"]["correct"] == 232
    assert result["routeWins"] == result["routeLosses"] == 2
    extra = read_rows(STRESS, stress=True)
    assert len(extra) == 89 and all(r["phaseWords"] == 0 for r in extra)
    assert not {r["provider"] for r in records}.intersection(r["provider"] for r in extra)
    hard = analyze(extra)
    assert hard["decisions"]["raw"] == {"correct": 50, "calls": 89}
    assert hard["decisions"]["jjm70"] == {"correct": 54, "calls": 58}
    assert (hard["routeWins"], hard["routeLosses"]) == (11, 7)
    assert hard["decisions"]["jjmBlend"]["correct"] == 59
    assert hard["queues"]["jjm"]["escaped"] == 10
    assert hard["queues"]["direct"]["escaped"] == 5


@pytest.mark.parametrize("stress", [False, True])
def test_route_changes_explain_the_score_difference_in_every_group(stress):
    rows = read_rows(STRESS, stress=True) if stress else read_rows()
    for name, group in study(rows, stress).items():
        scores = group["decisions"]
        delta = scores["jjm70"]["correct"] - scores["raw"]["correct"]
        assert group["routeWins"] - group["routeLosses"] == delta, name


def test_routing_forwards_only_single_low_score_holds(monkeypatch):
    from jjm import errors
    from trials import status_route

    calls, reasons = [], []
    record = dict(profile_id="jev", requirements=dict(min_top_mass=None))

    def fake(req, profiles):
        calls.append(req["profile_id"])
        codes = list(reasons) if calls[-1] == "cpu" else []
        return {"results": [dict(status="evaluated", prediction=dict(selected="identified"),
                                 acceptance=dict(status="hold" if codes else "pass", reason_codes=codes),
                                 provenance=dict(runtime=dict(adapter_calls=1)))]}

    monkeypatch.setattr(status_route, "evaluate", fake)
    assert status_route.route(record, {})["calls"] == 0
    reasons.append(errors.TOP_MASS_BELOW_MINIMUM)
    assert status_route.route(record, {})["calls"] == 1
    reasons.append(errors.MISSING_REQUIRED_EVIDENCE)
    with pytest.raises(RuntimeError):
        status_route.route(record, {})
    assert calls == ["cpu", "cpu", "jev", "cpu"]
    assert record["requirements"]["min_top_mass"] is None
