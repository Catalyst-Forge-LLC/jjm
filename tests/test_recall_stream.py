from copy import deepcopy

import pytest

from trials import recall_stream as r


def fake(n=426):
    tags = {i: "technology" for i in range(1, n+1)}
    predictions = {i: [i, 0, [.8, .2, 0., 0.], 20] for i in tags}
    cues = {i: [i, ["road"], [0]*4, 5] for i in tags}
    return tags, r.old.prepare(list(tags), {"cpu": predictions}, "route", cues, 50)


def test_lag_budget_and_no_double_charging():
    tags, blocks = fake()
    result = r.paired(blocks, tags, 0)
    now, wait, case = [result[m] for m in ("immediate", "wait", "case")]
    assert now[3] == wait[3] and now[1] == wait[1]
    assert now[2][0]["uid"] is None
    assert wait[2][0]["uid"] == 201 and wait[2][0]["lag"] == 1
    assert wait[3][200][3] == "technology"
    assert now[0][3]["proposals"] == 1 and not wait[0][3]["proposals"]
    assert wait[0][4]["proposals"] == 1
    assert all(r["proposals"] == 0 and r["changed"] == 0 for r in case[0])
    assert len(case[2]) == sum(row["cards"] for row in case[0]) > 0
    assert len({x["uid"] for x in case[2]}) == len(case[2])
    assert not wait[0][-1]["returns"]
    for i, row in enumerate(case[0]):
        for mode in ("random", "gap"):
            assert row["reviews"] == result[mode][0][i]["reviews"]
            assert row["extra"] == result[mode][0][i]["extra"]
    extra = sum(row["extra"] for row in case[0])
    assert sum(row["reviews"] for row in case[0]) == 43 + extra
    assert 0 < extra < len(case[2])
    assert sum(c["queued"] for c in r.annotate(case[2], case[3], case[1])) == len(case[2])-extra
    cards = r.annotate(wait[2], wait[3], wait[1])
    assert cards[0]["impact"][0] > 0 and cards[0]["queued"]
    assert not any(k in wait[2][0] for k in ("after", "impact"))


def test_no_support_crosses_feedback_boundary():
    tags, blocks = fake(225)
    changed = tags | dict.fromkeys(range(201, 226), "business")
    for mode in ("case", "wait", "selective"):
        a, b = [r.replay(blocks, y, 0, mode) for y in (tags, changed)]
        assert a[2] == b[2]
        assert all(x[:5] == z[:5] for x, z in zip(a[3], b[3], strict=True))
        assert a[0][-1]["residual"] != b[0][-1]["residual"]
    with pytest.raises(ValueError):
        r.replay(blocks, tags, 1, "random")


def test_bridge_checks_earlier_results():
    tags, blocks = fake()
    results = r.paired(blocks, tags, 0)
    paths = {}
    for mode, previous in (("immediate", "guarded"), ("base", "base")):
        rows, _, _, journal = results[mode]
        totals = [sum(row[k] for row in rows) for k in r.old.COUNT_KEYS]
        paths[previous] = dict(example=dict(journal=journal), seeds=[totals+[1]])
    bridge = dict(paths=deepcopy(paths))
    r.paired(blocks, tags, 0, bridge)
    bridge["paths"]["base"]["seeds"][0][0] -= 1
    with pytest.raises(ValueError, match="previous"):
        r.paired(blocks, tags, 0, bridge)
