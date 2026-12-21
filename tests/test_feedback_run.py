from contextlib import nullcontext
import io
import json

import pytest

from trials import feedback_run as c


def test_collection_uses_only_titles(monkeypatch):
    m = dict(stream=[[4, "business"], [1, "technology"]])
    monkeypatch.setattr(c, "FROZEN", c.fingerprint(m))
    monkeypatch.setattr(c.source, "split", lambda archive: (m, [(5, "warm")], [(4, "A", "tag"), (1, "B")]))
    monkeypatch.setattr(c.grid, "connection", lambda host: nullcontext(({}, object())))
    monkeypatch.setattr(c.grid, "guard", lambda server: "test")
    titles = []

    def predict(p, model, req):
        titles.append(req["state"]["content"])
        return dict(selected="business", weights=dict(zip(c.news.OPTIONS, [1, 0, 0, 0])))

    monkeypatch.setattr(c, "predict", predict)
    buf = io.StringIO()
    c.collect(None, "jev", "stub", buf)
    data = json.loads(buf.getvalue())
    assert titles == ["warm", "A", "B"] and list(c.audit(data, m, "jev")) == [4, 1]
    for bad in (dict(data, failure="Timeout"), dict(data, rows=data["rows"][:-1]),
                dict(data, rows=data["rows"][::-1]), dict(data, identity={})):
        with pytest.raises(ValueError):
            c.audit(bad, m, "jev")
    with pytest.raises(ValueError):
        c.audit(data, {}, "jev")
