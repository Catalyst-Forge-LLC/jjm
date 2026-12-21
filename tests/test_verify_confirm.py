from copy import deepcopy

import pytest

from trials import verify_confirm as c, verify_policy as p


def test_only_chosen_passages_are_sent_in_repeat(monkeypatch):
    ids = list(range(1, 33))
    first = [.7, .2, .1, 0]
    second = [.1, .1, .1, .7]
    models = {k: {"classes": [v], "coef": [[0]*n], "intercept": [0.]}
              for k, v, n in [("gain", "gain", 14), ("risk", "wrong", 10)]}
    saved = dict(models=models, model_digest=c.fingerprint(models), fit_ns=12,
                 signatures=dict.fromkeys(p.METHODS, "test"), policy_ns=dict.fromkeys(p.METHODS, 1),
                 sources=dict(manifest=c.grid.FROZEN, server="test"))
    articles = {i: (i, None, str(i)) for i in ids}
    features = {i: {line: [i, line, first, 10] for line in (0, 2, 3)} for i in ids}
    monkeypatch.setattr(c.local, "local_rows", lambda cpu, q, a, body: [a[0], 2, list(features[a[0]].values())])
    monkeypatch.setattr(c, "passages", lambda body: [(2, "early"), (3, "late")])
    calls = []

    def call(profiles, model, q, article, line=0, passage=""):
        calls.append((article[0], line, passage))
        return [article[0], line, second if line else first, 10]

    monkeypatch.setattr(c.grid, "call", call)
    data = dict(model=c.grid.DIGEST, manifest=c.grid.FROZEN, rendering=c.grid.RENDERING_DIGEST,
                coefficients=saved["model_digest"], version="test", warm_ns=1, local_warm_ns=1,
                fits={k: dict(available=a, fitted=b, ns=1) for k, (a, b) in c.FIT_COUNTS.items()})
    c.execute(articles, [{"text": ""} for _ in ids], None, None, None, models, data)
    assert len(calls) == 52 and all(line == 0 and not text for _, line, text in calls[:32])
    assert sorted(calls[32:]) == [(i, 2, "early") for i in ids[:20]]
    titles, answers, pairs, ranking = c.audit(data, saved, features)
    assert len(pairs) == 20 and titles[1] == first and answers[1] == second
    for key, value in (("ns", 1), ("failure", "ConnectionError"), ("local_digest", "?"),
                       ("risk", []), ("second", data["second"][:-1]), ("titles", data["titles"][::-1])):
        with pytest.raises(ValueError):
            c.audit(dict(data, **{key: value}), saved, features)
    tamper = deepcopy(data)
    tamper["second"][0][1] = 3
    with pytest.raises(ValueError):
        c.audit(tamper, saved, features)
