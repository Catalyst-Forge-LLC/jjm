from copy import deepcopy

import pytest

from trials import verify_fit as f


def sample():
    labels = [[1, "politics"], [2, "crime"], [3, "crime"]]
    cal = {i: {line: [i, line, [1., 0., 0., 0.], 20] for line in (0, 4)} for i, _ in labels}
    test = {i: {line: [i, line, [0., 1., 0., 0.], 50] for line in (0, 3)} for i in range(10, 35)}
    data = dict(calibration=cal, test=test)
    return dict(calibration=labels), dict(version="local"), dict(sklearn=pytest.importorskip("sklearn").__version__), data, data, dict.fromkeys(test, 10)


def test_held_out_labels_unavailable_and_times_preserved():
    trials = sample()
    saved = f.freeze(trials)
    assert saved["models"]["risk"]["counts"] == {"right": 2, "wrong": 4}
    assert saved["models"]["change"]["counts"] == {"same": 3}
    saved["policy_ns"]["T"] = 88
    first = f.replay(trials, saved)
    assert first["T"]["time_ns"]["policy"] == 88
    trials[0]["test"] = [[10, "sports"]]
    assert f.replay(trials, saved) == first


def test_reject_changed_records():
    trials = sample()
    original = f.freeze(trials)
    for key, k, v in (("models", "gain", {}), ("sources", "local", "?"),
                      ("policy_ns", "T", True), ("signatures", "C", "?")):
        saved = deepcopy(original)
        saved[key][k] = v
        with pytest.raises(ValueError):
            f.replay(trials, saved)
