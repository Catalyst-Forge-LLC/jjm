import http.client
import json
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from jjm import errors
from jjm.adapters import autotrust
from jjm.contract import load_request, validate_shape
from jjm.engine import evaluate, evaluate_batch
from jjm.profiles import capabilities, load_profiles

PROFILE = "examples/jev/profile.json"
CFG = json.loads(Path(PROFILE).read_text())["profiles"][0]
TAGS = {"models": [{"name": CFG["model"], "digest": CFG["digest"]}]}


def example():
    return load_request(Path("examples/jev/request.json").read_bytes())


def reply(weights, selected):
    return {"model": CFG["model"], "answers": {"verdict": {
        "type": "choice", "choice": selected, "probabilities": weights,
    }}}


def test_native_envelopes_and_pin(monkeypatch):
    calls = []

    def send(self, path, deadline, data=None):
        calls.append((path, data))
        if data is None:
            return TAGS
        q = data["questions"]["verdict"]
        assert "Dispatch logged 19 crates." in data["state"]
        assert "loading slip" in data["state"]
        if "supported" in q["criteria"]:
            assert q["instructions"].endswith("Dispatch logged at least 20 crates.")
            return reply({"contradicted": .7, "supported": .1, "not_observable": .2}, "contradicted")
        assert q["criteria"] == {"crates": "Crates", "bags": "Bags"}
        return reply({"bags": .2, "crates": .8}, "crates")

    monkeypatch.setattr(autotrust.AutoTrust, "_call", send)
    profiles = load_profiles(PROFILE)
    caps = capabilities(profiles["jev"])
    validate_shape(caps, "capabilities")
    assert caps["methods"] == ["autotrust:systemone"]
    assert not calls
    req = example()
    req["state"]["evidence"] = [{"id": "slip", "observed_at": None, "kind": "text", "content": "loading slip"}]
    a, b = evaluate_batch([req], profiles)[0]["results"]
    assert [p for p, _ in calls] == ["/api/tags", "/v1/systemone"] * 2
    assert a["acceptance"]["reason_codes"] == ["OUTCOME_NOT_ACCEPTED"]
    assert b["prediction"]["selected"] == "crates"
    assert b["acceptance"]["status"] == "pass"
    prov = b["provenance"]
    assert prov["model"]["revision"] == CFG["digest"]
    assert prov["runtime"]["numeric_path"] == "provider_native"
    assert prov["diagnostics"]["tag_digest_matched"]
    assert "127.0.0.1" not in json.dumps(prov)


@pytest.mark.parametrize("change", [
    {"endpoint": url} for url in ["http://example.com:11434", "http://8.8.8.8:11434", "http://localhost:1/p",
                                  "http://name@127.0.0.1:80", "http://localhost", "file:///tmp", "http://[::]:80"]
] + [{"digest": "untrusted"}, {"model": "autotrust-jev"}, {"proxy": "foo"}])
def test_operator_config(change):
    with pytest.raises(errors.RequestError):
        autotrust.config({**CFG, **change})


def test_preflight_and_mismatch_withhold_state(monkeypatch):
    paths = []

    def tags(self, path, deadline, data=None):
        paths.append(path)
        assert data is None
        return {"models": [{"name": CFG["model"], "digest": "b" * 64}]}

    monkeypatch.setattr(autotrust.AutoTrust, "_call", tags)
    req = example()
    req["requirements"]["require_verified_model_revision"] = True
    profiles = load_profiles(PROFILE)
    assert all(i["status"] == "abstained" for i in evaluate(req, profiles)["results"])
    assert not paths
    for item in evaluate(example(), profiles)["results"]:
        assert item["error"]["code"] == errors.MODEL_IDENTITY_UNKNOWN
        assert item["prediction"] is None
    assert paths == ["/api/tags"] * 2


@pytest.mark.parametrize("bad", [
    {}, {"answers": []}, reply({"crates": 1}, "crates"), reply({"crates": True, "bags": 0}, "crates"),
    reply({"crates": .7, "bags": .3}, "bags"), reply({"crates": .7, "bags": .4}, "crates"),
    reply({"crates": "0.4", "bags": .6}, "bags"), reply({"crates": .2, "bags": .8, "extra": 0}, "bags"),
    {**reply({"crates": .2, "bags": .8}, "bags"), "model": "other"},
])
def test_bad_reply_never_predicted(monkeypatch, bad):
    monkeypatch.setattr(autotrust.AutoTrust, "_call",
                        lambda self, path, deadline, data=None: TAGS if data is None else bad)
    result = evaluate(example(), load_profiles(PROFILE))["results"][1]
    assert result["acceptance"]["status"] == "reject"
    assert result["prediction"] is None


@pytest.mark.parametrize("status,body,failure,code", [
    (302, b"", None, errors.BACKEND_UNAVAILABLE),
    (503, b"private record", None, errors.BACKEND_UNAVAILABLE),
    (200, b"", OSError("private record"), errors.BACKEND_UNAVAILABLE),
    (200, b"", TimeoutError(), errors.BACKEND_TIMEOUT),
    (200, b"", http.client.BadStatusLine("private record"), errors.BACKEND_UNAVAILABLE),
    (200, b'{"a":1,"a":2}', None, errors.INCOMPLETE_LABEL_DISTRIBUTION),
    (200, b'{"a":NaN}', None, errors.INCOMPLETE_LABEL_DISTRIBUTION),
    (200, b" " * 1048577, None, errors.INCOMPLETE_LABEL_DISTRIBUTION),
], ids=["redirect", "unavailable", "io", "timeout", "status", "duplicate", "nan", "oversize"])
def test_http_failures(monkeypatch, status, body, failure, code):
    conn = MagicMock()
    response = conn.getresponse.return_value
    response.status = status
    response.read.return_value = body
    conn.getresponse.side_effect = failure
    factory = MagicMock(return_value=conn)
    monkeypatch.setattr(http.client, "HTTPConnection", factory)
    adapter = load_profiles(PROFILE)["jev"].adapter()
    with pytest.raises(errors.AdapterError) as caught:
        adapter._call("/api/tags", time.monotonic() + 1)
    assert caught.value.code == code
    assert "private record" not in str(caught.value)
    conn.close.assert_called_once()
    with pytest.raises(errors.AdapterError, match="BACKEND_TIMEOUT"):
        adapter._call("/api/tags", 0)
    factory.assert_called_once()
