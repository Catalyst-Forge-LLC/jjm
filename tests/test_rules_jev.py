from contextlib import nullcontext
import io
import json

import pytest

from trials import rules_jev as j


def test_collect_only_titles_and_stop_on_failure(monkeypatch):
    m = {k: [[i, "crime"]] for i, k in enumerate(j.GROUPS, 1)}
    train = [(5, None, "warm", "politics")]
    groups = {k: [(i, None, k, "crime")] for i, k in enumerate(j.GROUPS, 1)}
    monkeypatch.setattr(j, "FROZEN", j.fingerprint(m))
    monkeypatch.setattr(j.grid, "connection", lambda host: nullcontext(({}, object())))
    monkeypatch.setattr(j.grid, "guard", lambda server: "v")
    calls = []

    def call(profiles, key, q, article):
        i, _, title = article
        calls.append(title)
        return [i, 0, [1, 0, 0, 0], 42]

    monkeypatch.setattr(j.grid, "call", call)
    buf = io.StringIO()
    j.collect(m, train, groups, "stub", buf)
    assert calls == ["warm", *j.GROUPS]
    data = json.loads(buf.getvalue())
    assert j.audit(data, m)["test"][3][3] == 42
    data["groups"]["test"].clear()
    with pytest.raises(ValueError):
        j.audit(data, m)
    monkeypatch.setattr(j.grid, "call", lambda *args: (_ for _ in ()).throw(TimeoutError()))
    buf = io.StringIO()
    with pytest.raises(TimeoutError):
        j.collect(m, train, groups, "stub", buf)
    assert json.loads(buf.getvalue())["failure"] == "TimeoutError"
