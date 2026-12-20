"""Explicit, operator-selected routing between two real profiles.

The cutoff selects a stage. It cannot replace a requirement or turn a held
answer into an approved decision. Each executed stage retains its own envelope.
"""
from __future__ import annotations

import time
from typing import Iterable

from jjm import ENGINE_VERSION, errors
from jjm.digest import digest
from jjm.engine import Evaluation, utc_now
from jjm.profiles import Profile
from jjm.replay import invalid, load_examples


def _policy(request, profiles, to, below, preview, verify_facts):
    if len(request["criteria"]) != 1:
        raise invalid("Routing needs one criterion per request.")
    if type(below) not in (int, float) or not 0 <= below <= 1:
        raise invalid("Choose a routing cutoff between 0 and 1.")
    if type(preview) is not bool or type(verify_facts) is not bool:
        raise invalid("Preview and verification flags must be booleans.")
    first = profiles.get(request["profile_id"])
    second = profiles.get(to) if isinstance(to, str) else None
    if not first or not second or first.execution_mode != "real" or second.execution_mode != "real":
        raise invalid("Choose configured real profiles for both routing stages.")
    if first.id == second.id or (first.adapter_name == second.adapter_name and first.config == second.config):
        raise invalid("The routing destination must differ from the first profile.")
    return {"primary": first.id, "secondary": second.id, "below": below,
            "preview": preview, "verify_facts": verify_facts}


def route(request: dict, profiles: dict[str, Profile], *, to: str, below: float,
          preview: bool = False, verify_facts: bool = False, clock=utc_now) -> dict:
    """Route one validated request, sharing its timeout across both stages."""
    policy = _policy(request, profiles, to, below, preview, verify_facts)
    started = time.monotonic()
    deadline = started + request["timeout_ms"] / 1000

    def run(pid):
        stage = Evaluation({**request, "profile_id": pid}, profiles[pid], clock=clock, verify_facts=verify_facts)
        stage.deadline = deadline
        return stage.run()

    primary = run(policy["primary"])
    first = primary["results"][0]
    final = first
    secondary = None
    path = "blocked"
    if first["acceptance"]["status"] == "pass":
        if first["prediction"]["top_mass"] >= below:
            path = "primary"
        elif preview:
            path = "preview"
        else:
            path = "secondary"
            secondary = run(to)
            final = secondary["results"][0]

    status = "hold" if path == "preview" else final["acceptance"]["status"]
    codes = ["ROUTE_PREVIEW"] if path == "preview" else final["acceptance"]["reason_codes"]
    provenance = first["provenance"]
    source = profiles[policy["primary"]]
    # A cold lookup can fail before discovering the Ollama revision. Bind the policy
    # to the operator's configuration and compare resolved identities on scored rows.
    source_id = provenance["effective_config_digest"]
    if source.ollama_embeddings:
        source_id = digest({"generation": source.generation, "config": source.config,
                            "adapter": provenance["adapter_version"], "rendering": provenance["rendering_digest"]})
    fingerprint = digest({"version": 1, **policy, "criterion": provenance["criterion_digest"],
                          "checks": provenance["policy_digest"], "from": source_id,
                          "to": profiles[to].generation})
    return {
        "kind": "jjm.route.v1", "engine": ENGINE_VERSION, "request_id": request["request_id"],
        "policy": policy, "route_digest": fingerprint, "path": path,
        "primary_score": (first["prediction"] or {}).get("top_mass"),
        "status": status, "reason_codes": codes,
        "selected": final["prediction"]["selected"] if status == "pass" else None,
        "secondary_calls": final["provenance"]["runtime"]["adapter_calls"] if secondary else 0,
        "elapsed_ms": round((time.monotonic() - started) * 1000, 3),
        "primary": primary, "secondary": secondary,
    }


def summarize(rows, *, labeled):
    paths = {p: sum(r["path"] == p for r in rows) for p in ("primary", "secondary", "blocked", "preview")}
    gates = {s: sum(r["status"] == s for r in rows) for s in ("pass", "hold", "reject")}
    calls = [r["secondary_calls"] for r in rows]
    summary = {
        "total": len(rows), "paths": paths, "gates": gates,
        "secondary_calls": None if None in calls else sum(calls),
        "held": [r["line"] for r in rows if r["status"] == "hold"],
        "rejected": [r["line"] for r in rows if r["status"] == "reject"],
    }
    if labeled:
        passed = [r for r in rows if r["status"] == "pass"]
        correct = sum(r["selected"] == r["label"] for r in passed)
        eligible = [r for r in rows if r["primary_selected"] is not None]
        primary_errors = [r for r in eligible if r["primary_selected"] != r["label"]]
        summary.update(primary_scored=len(eligible), primary_errors=len(primary_errors),
                       primary_errors_referred=sum(r["path"] in ("preview", "secondary") for r in primary_errors),
                       correct=correct, errors=len(passed)-correct,
                       accuracy=correct / len(passed) if passed else None,
                       fixes=sum(r["primary_selected"] != r["label"] == r["selected"] for r in passed),
                       regressions=sum(r["primary_selected"] == r["label"] != r["selected"] for r in passed))
    return summary


def route_batch(template: dict, lines: Iterable[bytes], profiles: dict[str, Profile], *, to: str,
                below: float, preview: bool = False, verify_facts: bool = False, labeled: bool = False,
                clock=utc_now) -> dict:
    """Validate timestamped JSONL states up front. Return compact results with no state text."""
    if type(labeled) is not bool:
        raise invalid("The labeled flag must be a boolean.")
    policy = _policy(template, profiles, to, below, preview, verify_facts)
    examples = load_examples(template, lines, labeled=labeled)
    rows = []
    identities = {}
    route_id = None
    for number, request, label in examples:
        receipt = route(request, profiles, to=to, below=below, preview=preview,
                        verify_facts=verify_facts, clock=clock)
        if route_id is not None and receipt["route_digest"] != route_id:
            raise errors.ExecutionError(errors.ARTIFACT_MISMATCH, "Routing policy changed during the batch.")
        route_id = receipt["route_digest"]
        for key in ("primary", "secondary"):
            if receipt[key] is None:
                continue
            item = receipt[key]["results"][0]
            # A failed pin check has no prediction. A preflight revision hold has no error.
            if item["error"] and item["error"]["code"] == errors.MODEL_IDENTITY_UNKNOWN:
                raise errors.ExecutionError(errors.MODEL_IDENTITY_UNKNOWN,
                                            f"Batch stopped at {key} on line {number}. Check the pinned model revision.")
            if item["prediction"] is None:
                continue
            prov = item["provenance"]
            identity = {"config": prov["effective_config_digest"],
                        "artifact": prov["diagnostics"].get("artifact_id") or prov["validation"]["artifact_id"]}
            if identities.setdefault(key, identity) != identity:
                raise errors.ExecutionError(errors.ARTIFACT_MISMATCH, "Profile or fitted head changed while routing.")
        primary = receipt["primary"]["results"][0]
        prediction = primary["prediction"] or {}
        row = {key: receipt[key] for key in ("path", "status", "reason_codes", "selected", "secondary_calls")}
        row.update(line=number, primary_score=prediction.get("top_mass"),
                   primary_selected=prediction.get("selected") if primary["acceptance"]["status"] == "pass" else None)
        if labeled:
            row["label"] = label
        rows.append(row)
    return {"kind": "jjm.route-batch.v1", "engine": ENGINE_VERSION, "policy": policy,
            "route_digest": route_id, "profiles": identities,
            "summary": summarize(rows, labeled=labeled), "rows": rows}
