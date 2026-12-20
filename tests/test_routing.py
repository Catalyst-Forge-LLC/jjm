"""End-to-end route checks with instrumented adapters, no remote model."""
import copy
import json
from pathlib import Path

import pytest

from jjm import errors
from jjm.adapters.base import AdapterOutput
from jjm.adapters.synthetic import SyntheticAdapter
from jjm.cli import main
from jjm.contract import load_request
from jjm.profiles import Profile, synthetic_profile
from jjm.routing import route, route_batch


def request():
    req = load_request(Path("examples/jev/request.json").read_bytes())
    req["criteria"] = req["criteria"][:1]
    req["criteria"][0]["accept_outcomes"] = []
    return req


class Fixed(SyntheticAdapter):
    execution_mode = "real"
    numeric_path = "provider_native"

    def __init__(self, name, index, vector=None):
        self.name, self.index = name, index
        self._vector = vector
        self.calls = []

    def model_identity(self):
        return {**super().model_identity(), "id": self.name}

    def evaluate(self, state_text, compiled):
        self.calls.append((state_text, compiled.question_text))
        if self.index is None and self._vector is None:
            raise errors.AdapterError(errors.BACKEND_UNAVAILABLE, "unavailable")
        if self._vector is not None:
            return AdapterOutput(list(self._vector), 1, 1)
        return AdapterOutput([float(i == self.index) for i in range(compiled.k)], 1, 1)


def fake(name, index, vector=None):
    return Profile(name, "1", "real", "stub", {"model": name}, lambda: Fixed(name, index, vector))


def pair():
    return {"jev": fake("jev", 0, [0.6, 0.3, 0.1]), "other": fake("other", 1)}


def test_cutoff_is_strict_and_does_not_load_destination():
    req, profiles = request(), pair()
    original = copy.deepcopy(req)
    for threshold in (0, 0.59, 0.6):
        result = route(req, profiles, to="other", below=threshold)
        assert (result["path"], result["selected"], result["status"]) == ("primary", "supported", "pass")
        assert result["secondary"] is None and result["secondary_calls"] == 0
    assert profiles["other"]._adapter is None
    preview = route(req, profiles, to="other", below=0.61, preview=True)
    assert preview["path"] == "preview" and preview["status"] == "hold"
    assert preview["selected"] is None and preview["secondary_calls"] == 0
    assert profiles["other"]._adapter is None
    result = route(req, profiles, to="other", below=0.61)
    assert result["route_digest"] != preview["route_digest"]
    assert result["primary"]["results"][0]["prediction"]["selected"] == "supported"
    assert result["secondary"]["results"][0]["prediction"]["selected"] == "contradicted"
    assert result["path"] == "secondary" and result["selected"] == "contradicted"
    assert result["secondary_calls"] == 1
    assert profiles["other"].adapter().calls == profiles["jev"].adapter().calls[-1:]
    assert req == original


@pytest.mark.parametrize("value", [None, "0.8", True, float("nan"), float("inf"), -0.01, 1.01])
def test_invalid_cutoff_precedes_adapters(value):
    profiles = pair()
    with pytest.raises(errors.RequestError):
        route(request(), profiles, to="other", below=value)
    assert profiles["jev"]._adapter is None


def test_invalid_destination_or_multi_criterion_never_starts():
    profiles = {**pair(), "synthetic": synthetic_profile(), "alias": fake("jev", 0)}
    for target in ("jev", "missing", "synthetic", "alias", None):
        with pytest.raises(errors.RequestError):
            route(request(), profiles, to=target, below=0.9)
    with pytest.raises(errors.RequestError):
        route(load_request(Path("examples/jev/request.json").read_bytes()), profiles, to="other", below=0.9)
    assert profiles["jev"]._adapter is None


@pytest.mark.parametrize("code", [errors.MISSING_REQUIRED_EVIDENCE, errors.OUTCOME_NOT_ACCEPTED,
                                  errors.TOP_MASS_BELOW_MINIMUM, errors.FACT_DISAGREEMENT,
                                  errors.STATE_TOO_OLD, errors.BACKEND_UNAVAILABLE])
def test_no_other_hold_can_send_data(code):
    req, profiles = request(), pair()
    if code == errors.MISSING_REQUIRED_EVIDENCE:
        req["criteria"][0]["required_evidence_ids"] = ["invoice"]
    if code == errors.OUTCOME_NOT_ACCEPTED:
        req["criteria"][0]["accept_outcomes"] = ["contradicted"]
    if code == errors.TOP_MASS_BELOW_MINIMUM:
        req["requirements"]["min_top_mass"] = 0.7
    if code == errors.STATE_TOO_OLD:
        req["state"]["observed_at"] = "2000-01-01T12:00:00Z"
        req["requirements"]["max_state_age_seconds"] = 1
    if code == errors.BACKEND_UNAVAILABLE:
        profiles["jev"] = fake("jev", None)
    result = route(req, profiles, to="other", below=1, verify_facts=code == errors.FACT_DISAGREEMENT)
    assert result["path"] == "blocked" and result["status"] != "pass"
    assert result["selected"] is None and code in result["reason_codes"]
    assert profiles["other"]._adapter is None


def test_second_stage_hold_or_rejection_never_returns_first_choice():
    req, profiles = request(), pair()
    req["criteria"][0]["accept_outcomes"] = ["supported"]
    held = route(req, profiles, to="other", below=0.9)
    assert held["status"] == "hold" and held["selected"] is None
    assert errors.OUTCOME_NOT_ACCEPTED in held["reason_codes"]
    profiles["other"] = fake("other", None)
    failed = route(req, profiles, to="other", below=0.9)
    assert failed["status"] == "reject" and failed["selected"] is None
    assert failed["secondary_calls"] is None


def test_no_new_deadline_for_secondary(monkeypatch):
    profiles = pair()
    deadlines = []
    for profile in profiles.values():
        adapter = profile.adapter()

        def bounded(state, criterion, deadline, current=adapter):
            deadlines.append(deadline)
            return current.evaluate(state, criterion)

        monkeypatch.setattr(adapter, "evaluate_with_deadline", bounded, raising=False)
    route(request(), profiles, to="other", below=1)
    assert len(deadlines) == 2 and deadlines[0] == deadlines[1]


def examples():
    return [json.dumps({"state": request()["state"], "label": label}).encode()
            for label in ("supported", "contradicted", "not_observable")]


def test_batch_counts_correctness_only_for_passes_and_skips_blank_lines():
    req, profiles = request(), pair()
    lines = [b""] + examples()
    result = route_batch(req, lines, profiles, to="other", below=0.7, labeled=True)
    s = result["summary"]
    assert s["secondary_calls"] == s["paths"]["secondary"] == 3
    assert (s["correct"], s["errors"], s["fixes"], s["regressions"]) == (1, 2, 1, 1)
    assert s["accuracy"] == pytest.approx(1/3)
    assert req["state"]["content"] not in json.dumps(result)
    preview = route_batch(req, lines, profiles, to="other", below=0.7, labeled=True, preview=True)
    assert preview["summary"]["accuracy"] is None
    assert preview["summary"]["primary_scored"] == 3
    assert preview["summary"]["primary_errors_referred"] == preview["summary"]["primary_errors"] == 2
    assert preview["summary"]["held"] == [2, 3, 4]
    assert preview["summary"]["regressions"] == preview["summary"]["secondary_calls"] == 0
    assert len(profiles["other"].adapter().calls) == 3
    live = route_batch(req, lines, profiles, to="other", below=0.7)
    assert all("label" not in row for row in live["rows"])
    assert "accuracy" not in live["summary"]


@pytest.mark.parametrize("stage", ["primary", "secondary"])
def test_batch_stops_on_autotrust_tag_change(monkeypatch, stage):
    from jjm.adapters.autotrust import AutoTrust
    from jjm.profiles import load_profiles

    profiles = load_profiles("examples/jev/profile.json")
    profiles["cpu"] = fake("cpu", 0, [0.6, 0.3, 0.1])
    req = request()
    req["profile_id"], dest = ("jev", "cpu") if stage == "primary" else ("cpu", "jev")
    lines = [json.dumps({"state": {**req["state"], "content": text}}).encode()
             for text in ("first record", "withheld record", "later record")]
    calls = []

    def send(self, path, deadline, data=None):
        calls.append((path, data))
        if path == "/api/tags":
            pin = self.cfg["digest"] if len(calls) == 1 else "b" * 64
            return {"models": [{"name": self.cfg["model"], "digest": pin}]}
        return {"model": self.cfg["model"], "answers": {"verdict": {
            "type": "choice", "choice": "supported",
            "probabilities": {"supported": 0.6, "contradicted": 0.3, "not_observable": 0.1}}}}

    monkeypatch.setattr(AutoTrust, "_call", send)
    with pytest.raises(errors.ExecutionError) as caught:
        route_batch(req, lines, profiles, to=dest, below=0.7)
    assert caught.value.code == errors.MODEL_IDENTITY_UNKNOWN
    assert stage in caught.value.message and "line 2" in caught.value.message
    assert "record" not in caught.value.message
    assert [path for path, _ in calls] == ["/api/tags", "/v1/systemone", "/api/tags"]
    assert calls[0][1] is calls[2][1] is None
    assert "first record" in calls[1][1]["state"]
    assert len(profiles["cpu"].adapter().calls) == (1 if stage == "primary" else 2)


def test_batch_revision_requirement_holds_without_a_pin_failure():
    req, profiles = request(), pair()
    req["requirements"]["require_verified_model_revision"] = True
    result = route_batch(req, examples(), profiles, to="other", below=0.7)
    assert result["summary"]["held"] == [1, 2, 3]
    assert all(row["reason_codes"] == [errors.MODEL_IDENTITY_UNKNOWN] for row in result["rows"])
    assert not profiles["jev"].adapter().calls and profiles["other"]._adapter is None


def test_invalid_last_example_prevents_any_calls():
    profiles = pair()
    for lines in ([], examples()+[b'{}'], examples()+[b'{"label":"invalid"}']):
        with pytest.raises(errors.RequestError):
            route_batch(request(), lines, profiles, to="other", below=0.7, labeled=True)
    assert profiles["jev"]._adapter is None


def test_cli_json(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr("jjm.cli.load_profiles", lambda _: pair())
    path = tmp_path / "request.json"
    path.write_text(json.dumps(request()))
    args = ["route", "--request", str(path), "--to", "other", "--below", "0.70"]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["path"] == "secondary"
    assert main(args + ["--preview"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "hold"
    assert main(args + ["--labeled"]) == 2
    assert main(args + ["--profile", "x"]) == 2
    capsys.readouterr()
    data = tmp_path / "states.jsonl"
    data.write_bytes(b"\n".join(examples()))
    assert main(args + ["--examples", str(data), "--labeled"]) == 0
    assert json.loads(capsys.readouterr().out)["summary"]["fixes"] == 1


def test_real_cpu_demo_receipts_against_pinned_http_stub(tmp_path, monkeypatch, capsys):
    pytest.importorskip("sklearn")
    from jjm.adapters.autotrust import AutoTrust

    root = Path("examples/routing")
    config = json.loads((root / "profiles.json").read_bytes())
    cpu, jev = config["profiles"]
    cpu["artifacts"] = "test-heads"
    path = tmp_path / "profiles.json"
    path.write_text(json.dumps(config))
    args = ["--profiles", str(path)]
    assert main(args + ["fit", "--profile", "cpu", "--criterion", str(root / "criterion.json"),
                        "--examples", str(root / "train.jsonl"), "--label-source", "synthetic", "--promote"]) == 0
    capsys.readouterr()
    sent = []

    def send(self, path, deadline, data=None):
        if data is None:
            return {"models": [{"name": jev["model"], "digest": jev["digest"]}]}
        assert path == "/v1/systemone" and set(data) == {"model", "state", "questions"}
        sent.append(data["state"])
        weights = {k: float(k == "resolved") for k in data["questions"]["verdict"]["criteria"]}
        return {"model": jev["model"], "answers": {"verdict": {
            "type": "choice", "choice": "resolved", "probabilities": weights}}}

    monkeypatch.setattr(AutoTrust, "_call", send)
    args += ["route", "--request", str(root / "request.json"), "--to", "jev", "--below", "0.4",
             "--examples", str(root / "test.jsonl"), "--labeled"]
    assert main(args + ["--preview"]) == 0
    preview = json.loads(capsys.readouterr().out)
    assert not sent
    assert main(args + ["--summary"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert "rows" not in result
    assert 0 < len(sent) < 8
    assert len(sent) == result["summary"]["secondary_calls"] == preview["summary"]["paths"]["preview"]
    assert result["summary"]["primary_errors"] == preview["summary"]["primary_errors"]
    assert result["summary"]["errors"] == (result["summary"]["primary_errors"]
                                           - result["summary"]["fixes"] + result["summary"]["regressions"])


@pytest.mark.parametrize("cohort,saved", [("main", "primary"), ("hard", "external")])
def test_public_routing_matches_recorded_live_decisions_and_homepage(cohort, saved):
    """Replay frozen weights through the production cutoff without contacting a server."""
    from trials.status_data import CRITERION
    from trials.status_scores import STRESS, analyze, read_rows

    rows = read_rows() if cohort == "main" else read_rows(STRESS, stress=True)
    live = json.loads(Path(f"trials/status-{saved}-route.json").read_bytes())["rows"]
    req = load_request(Path("examples/routing/request.json").read_bytes())
    assert req["criteria"] == [CRITERION]
    req["requirements"]["allowed_methods"] = []
    profiles = {name: fake(name, 0) for name in ("cpu", "jev")}
    for row, expected in zip(rows, live, strict=True):
        profiles["cpu"].adapter()._vector = row["cpu"]
        profiles["jev"].adapter()._vector = row["jjm"]
        decision = route(req, profiles, to="jev", below=0.70)
        assert decision["status"] == "pass"
        assert decision["selected"] == expected["selected"]
        assert decision["secondary_calls"] == expected["calls"]

    page = Path("site/pages/about.md").read_text(encoding="utf-8")
    decisions = analyze(rows)["decisions"]
    for mode, key in (("cpu", "cpu"), ("70", "jjm70"), ("90", "jjm90"), ("jev", "raw")):
        card = page.split(f'route-result result-{cohort}-{mode}"', 1)[1].split("</p>", 1)[0]
        count, correct, calls = len(rows), decisions[key]["correct"], decisions[key]["calls"]
        assert f"{correct} of {count} labels matched" in card
        assert f"{calls} to the larger model" in card
        assert f"{correct / count:.1%}" in card
        assert ("Simulated" in card) == (mode == "90")
