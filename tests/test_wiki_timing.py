"""Offline coverage and wire parity for the second news study."""
import json
from copy import deepcopy
from datetime import date

import pytest

from jjm.adapters.autotrust import AutoTrust
from jjm.compile import render_state
from jjm.profiles import load_profiles
from trials import wiki_data as data
from trials.news_timing import CRITERION, OPTIONS, ROOT
from trials.paired import DIGEST, TAG
from trials.wiki_timing import decide, guard, request


def row(day, title, categories=("health",)):
    return dict(title=title, date=day, categories=categories)


def test_split_respects_time_gap_and_keeps_related_headlines_together():
    records = [
        row("2008-01-01", "Old pool separate"),
        row("2012-01-01", "Example unique project passes"),
        row("2015-01-01", "Example unique project passes today"),
        row("2014-10-01", "Inside the buffer"),
        row("2016-01-01", "Port lowers water level"),
        row("2016-01-03", "Port lowers water level again"),
        row("2016-01-04", "PORT LOWERS water level again!"),
        row("2017-01-01", "Multiple tags", ("health", "science and technology")),
        row(None, "Missing date")]
    train, later, counts = data.partition(records)
    assert [r[0] for r in train] == [1]
    assert [r[0] for r in later] == [6]
    assert counts == dict(ambiguous=1, missing=1, duplicate=1, buffer_or_crossing=3, other_group_members=1)


def test_frozen_evidence_before_inference(monkeypatch):
    manifest = json.loads(data.MANIFEST.read_bytes())
    assert manifest["plan"] == data.PLAN
    assert len({r[0] for r in manifest["test"]}) == data.SIZE
    assert all(day >= data.PLAN["test_from"] for _, _, day, _ in manifest["test"])
    assert sum(manifest["excluded"].values()) + sum(manifest["train_counts"].values()) + manifest["eligible_later"] == 21403
    for change in ("stale", "missing", "relabel"):
        current = deepcopy(manifest)
        if change == "stale":
            current["test"][0][3] = "0"*64
        elif change == "missing":
            current["test"].pop()
        else:
            current["test"][0][1] = "other"
        monkeypatch.setattr(data, "dataset", lambda _: ([], [], current))
        with pytest.raises(ValueError, match="frozen manifest"):
            data.verified(None)


def test_same_rendered_inputs_and_isolated_label(monkeypatch):
    template = json.loads((ROOT / "examples/routing/request.json").read_bytes())
    template.update(criteria=[CRITERION])
    req = request(template, (1, date(2016, 1, 1), "Synthetic headline", "hidden-label"))
    assert "hidden-label" not in json.dumps(req)
    profiles = load_profiles(str(ROOT / "examples/routing/profiles.json"))
    sent, checks = [], []

    def call(self, path, deadline, data=None):
        if path == "/api/tags":
            checks.append(path)
            return {"models": [dict(name=TAG, digest=DIGEST)]}
        assert path == "/v1/systemone"
        sent.append(data)
        return dict(model=TAG, answers=dict(verdict=dict(type="choice", choice="health",
                    probabilities={k: int(k == "health") for k in OPTIONS})))

    monkeypatch.setattr(AutoTrust, "_call", call)
    for mode in "HJD":
        assert decide(mode, req, profiles) == ("health", 1, None)
    assert len(checks) == 3
    assert sent[0] == sent[1] == dict(sent[2], state=render_state(req["state"]))
    assert sent[2]["state"] == "Synthetic headline"


def test_guard_rejects_other_loaded_models():
    class Busy:
        def _call(self, path, deadline, data):
            return {"models": [dict(name=TAG, digest=DIGEST if path == "/api/tags" else "other")]}
    with pytest.raises(RuntimeError, match="Another model"):
        guard(Busy())
