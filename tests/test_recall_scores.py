import pytest

from trials import recall_scores as scores
from trials import recall_stream as r


def test_declines_cost_the_same_and_blocking_time_is_separate():
    a = dict.fromkeys(r.KEYS, 0)
    a.update(n=50, reviews=5, correct=48, after=49, review_fixes=1, residual=1, edits=1, ns=1_000_000_000,
             proposals=1, asks=1, declines=1, lag=3, ask_items=1)
    scores.validate(a)
    with pytest.raises(ValueError):
        scores.validate(dict(a, declines=2))
    wait = scores.prior.cost(a)
    now = scores.prior.cost(dict(a, proposals=3, asks=0, declines=0, lag=0, ask_items=0))
    assert wait["human_s"] == 75+30+180+60
    assert wait["serial_s"] == wait["human_s"]+1
    gaps = scores.contrasts([wait], [now])
    assert gaps["human_s"]["mean"] == 120
    assert [v["mean"] for v in gaps["wait_sensitivity"].values()] == [120, 90, 0]


def test_evidence_replay_and_unobserved_end(monkeypatch):
    monkeypatch.setattr(scores, "SEEDS", 2)
    tags = dict.fromkeys(range(1, 201), "technology")
    predictions = {i: [i, 0, [.8, .2, 0., 0.], 20] for i in tags}
    cues = {i: [i, ["road"], [0]*4, 5] for i in tags}
    blocks = r.old.prepare(list(tags), {"cpu": predictions}, "route", cues, 50)
    material = {}, tags, blocks
    result = r.study("june", material, seeds=2)
    scores.audit(result, "june", material, full=True)
    summary, _, _ = scores.summarize(result)
    assert summary["means"]["wait"]["proposals"] == 0
    assert summary["delay_break_even_s"] is None
    result["paths"]["case"]["proof"][1] = "different"
    with pytest.raises(ValueError, match="replay"):
        scores.audit(result, "june", material, full=True)

def test_precedent_reading_cost_only_applies_to_extra_items():
    case = [dict(extra=2, serial_s=100), dict(extra=4, serial_s=160)]
    usual = [dict(serial_s=145), dict(serial_s=235)]
    d = scores.reading_costs(case, usual)
    assert d["break_even_s"] == 20
    assert d["serial_s_saved"] == {"0": 60, "15": 15, "30": -30, "60": -120}
    assert scores.reading_costs([dict(extra=0, serial_s=100)], usual[:1])["break_even_s"] is None
