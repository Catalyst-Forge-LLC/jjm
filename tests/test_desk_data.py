"""Freeze the evidence boundary and make timing failures visible without a network."""
from datetime import date
import json

import pytest

from trials import desk_data as desk
from trials.desk_run import decide
from trials.wiki_timing import request
from trials.news_timing import ROOT, CRITERION

TEXT = "A new reporting team at the city desk wrote about the meeting yesterday."


def test_lead_is_bounded_and_drops_archive_headers_and_credits():
    assert desk.lead("Health\n\nUnited States\n" + TEXT) == TEXT
    assert desk.lead("Science and technology" + TEXT) == ""
    assert desk.lead("health" + TEXT) == ""
    assert desk.lead(TEXT + " anchor=bad") == ""
    assert desk.lead("Image: " + TEXT) == ""
    assert desk.lead("Too short\n\n") == ""
    assert desk.lead("") == ""
    long = (TEXT + " ") * 20
    result = desk.lead(long)
    assert len(result) <= desk.CAP and long.startswith(result + " ")
    assert desk.content("headline", "") == "headline"


def test_frozen_sample_is_complement_of_previous_test():
    manifest = json.loads(desk.MANIFEST.read_bytes())
    previous = json.loads(desk.wiki.MANIFEST.read_bytes())
    assert manifest["plan"] == desk.PLAN
    assert desk.fingerprint(previous) == desk.PLAN["prior"]
    ids = {r[0] for r in manifest["sample"]}
    assert not ids.intersection(r[0] for r in previous["test"])
    assert len(ids) == desk.N == previous["eligible_later"] - len(previous["test"])
    assert sum(r[-1] is None for r in manifest["sample"]) == 5
    for rnd, modes in enumerate(desk.SCHEDULE):
        assert sorted(modes) == sorted("SHRCEL")
        assert sorted(desk.order(rnd)) == list(range(desk.N))


def test_title_and_lead_send_no_metadata():
    template = json.loads((ROOT / "examples/routing/request.json").read_bytes())
    template.update(criteria=[CRITERION])
    title = "Sample headline"
    record = (123, date(2018, 3, 4), desk.content(title, TEXT), "secret-tag")
    req = request(template, record)
    assert "secret-tag" not in json.dumps(req)
    assert desk.wiki.OPTIONS.keys() == {"business", "technology", "health", "entertainment"}
    assert req["state"]["content"] == title + "\n\n" + TEXT


def test_non_pass_stops_the_study(monkeypatch):
    monkeypatch.setattr("trials.desk_run.route", lambda *args, **kwargs: dict(status="hold", reason_codes=["bad"]))
    with pytest.raises(RuntimeError, match="bad"):
        decide("L", {}, {})
