from copy import deepcopy

import pytest

from trials import verify_policy as p


def row(uid, line, top, ns=10):
    return [uid, line, [.85 if i == top else .05 for i in range(4)], ns]


def constant(label, length):
    return dict(classes=[label], coef=[[0]*length], intercept=[0.])


MODELS = dict(change=constant("same", 14), gain=constant("loss", 14), risk=constant("right", 10))


def example():
    return {7: {0: row(7, 0, 1), 4: row(7, 4, 1), 8: row(7, 8, 2)},
            6: {0: row(6, 0, 1), 2: row(6, 2, 2)}, 3: {0: row(3, 0, 1)}}


def test_calibration_separates_harm_from_switch():
    pytest.importorskip("sklearn")
    data = example()
    models = p.calibrate({7: "crime", 6: "disasters", 3: "crime"}, data, data)
    assert models["change"]["counts"] == {"same": 1, "change": 2}
    assert models["gain"]["counts"] == {"neither": 1, "gain": 1, "loss": 1}
    assert models["risk"]["counts"] == {"right": 4, "wrong": 2}
    assert p.probability(p.fit([[1]], ["same"]), [2]) == {"same": 1}
    with pytest.raises(ValueError):
        p.calibrate({}, data, data)


def test_ties_negative_scores_strongest_challenge_and_missing_passage():
    local = example()
    titles = {i: rows[0][2] for i, rows in local.items()}
    for method in ("C", "G"):
        selected, opened, scores = p.choose(method, titles, local, MODELS, budget=1)
        assert selected == {7: 0, 6: 2, 3: 0} and opened == {3, 6, 7}
        assert scores[7][4] == scores[7][8] == (-1 if method == "G" else 0)
        assert p.choose(method, titles, local, MODELS)[0][7] == 4
    assert p.choose("D", titles, local, {})[0][7] == 8
    assert p.choose("M", titles, local, {}, budget=1)[:2] == ({7: 0, 6: 2, 3: 0}, {6})


def test_single_read_boundary_and_access():
    local = example()
    local[6][0][2] = [.70, .30, 0, 0]
    local[7][0][2] = [.35, .40, .25, 0]
    local[3][0][2] = [.4, .2, .2, .2]
    a = p.policy("A", example(), local, MODELS, {3: 5, 7: 5})
    assert a["selected"] == {7: 4, 6: 0, 3: 0}
    assert a["time_ns"]["local"] == 50 and a["time_ns"]["acquisition"] == 10
    assert a["calls"] == 3 and a["time_ns"]["jev"] == 30


@pytest.mark.parametrize("method,calls,cpu,read", [("G", 5, 60, 15), ("C", 5, 60, 15),
    ("D", 5, 30, 15), ("M", 5, 0, 10), ("T", 3, 0, 0)])
def test_charge_only_consumed_inputs(method, calls, cpu, read):
    data = example()
    alternative = deepcopy(data)
    reads = {i: 5 for i in data}
    first = p.policy(method, data, data, MODELS, reads)
    assert first["calls"] == calls and first["time_ns"]["jev"] == calls*10
    assert first["time_ns"]["local"] == cpu and first["time_ns"]["acquisition"] == read
    for uid, line in first["selected"].items():
        alternative[uid] = {k: v for k, v in data[uid].items() if k in (0, line)}
    second = p.policy(method, alternative, data, MODELS, reads)
    for key in ("choices", "ranking", "risks", "scores", "selected"):
        assert first[key] == second[key]
