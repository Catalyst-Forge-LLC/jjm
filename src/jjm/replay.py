"""Rank cases and replay labeled states against a fixed policy. Never changes a gate."""
from __future__ import annotations

import json
from collections import Counter
from itertools import groupby
from typing import Any, Iterable

from jjm import ENGINE_VERSION, errors
from jjm.contract import load_request, outcome_ids, parse_json_bytes
from jjm.engine import evaluate
from jjm.profiles import Profile


def invalid(message: str):
    return errors.RequestError(errors.INVALID_REQUEST, message)


def _budgets(values: Iterable[int]) -> list[int]:
    items = list(values)
    if not items or any(type(n) is not int or not 0 <= n <= 100 for n in items):
        raise invalid("Review budgets must be whole percentages from 0 to 100.")
    return sorted(set(items))


def review_curve(passed: list[tuple[float, bool]], budgets: Iterable[int]) -> list[dict]:
    """Rank existing passes only. Keep ties together. Labels affect counts, never rank."""
    budgets = _budgets(budgets)
    if not passed:
        return []
    total = len(passed)
    mistakes = sum(wrong for _, wrong in passed)
    ranked = sorted(passed, key=lambda row: row[0])
    blocks = []
    for margin, group in groupby(ranked, key=lambda row: row[0]):
        block = list(group)
        blocks.append((margin, len(block), sum(wrong for _, wrong in block)))
    points = []
    i = reviewed = found = 0
    for percent in budgets:
        capacity = total * percent // 100
        while i < len(blocks) and reviewed + blocks[i][1] <= capacity:
            _, size, missed = blocks[i]
            reviewed += size
            found += missed
            i += 1
        remaining = total - reviewed
        # A candidate for a *separate* replay. Respect the engine's 1e-9 gate tolerance.
        threshold = None
        if 0 < i < len(blocks):
            low, high = blocks[i - 1][0], blocks[i][0]
            midpoint = (low + high) / 2
            if low + 1e-9 < midpoint and midpoint <= high:
                threshold = midpoint
        points.append({
            "budget_percent": percent, "review": reviewed, "errors_in_review": found,
            "random_expected_errors_in_review": mistakes * reviewed / total,
            "remaining": remaining, "remaining_errors": mistakes - found,
            "remaining_accuracy": 1 - (mistakes - found) / remaining if remaining else None,
            "candidate_min_margin": threshold,
        })
    return points


def load_examples(template: dict, lines: Iterable[bytes], *, labeled: bool) -> list[tuple]:
    """Validate the entire set before the first call. Labels stay out of requests."""
    if len(template["criteria"]) != 1:
        raise invalid("Use one fixed criterion per request.")
    criterion = template["criteria"][0]
    allowed = outcome_ids(criterion)
    examples = []
    for number, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        row = parse_json_bytes(raw)
        if not isinstance(row, dict):
            raise invalid(f"Line {number} must be a JSON object.")
        if labeled and row.get("label") not in allowed:
            raise invalid(f"Line {number} needs a label matching one of the declared outcomes.")
        state = row.get("state")
        if not isinstance(state, dict) or "content" not in state:
            raise invalid(f"Line {number} needs state.content.")
        # Never reuse the template's evidence, ID, revision, or timestamp.
        if "observed_at" not in state:
            raise invalid(f"Line {number} needs its own state.observed_at timestamp.")
        state = {"id": f"row-{number}", "revision": "1", "evidence": [], **state}
        request = {**template, "state": state, "request_id": f"replay-{number}"}
        examples.append((number, load_request(json.dumps(request).encode()), row["label"] if labeled else None))
    if not examples:
        raise invalid("Provide at least one example.")
    return examples


def _score(template: dict, lines: Iterable[bytes], profiles: dict[str, Profile],
           budgets: Iterable[int], *, labeled: bool, checks: dict) -> dict[str, Any]:
    pid = template["profile_id"]
    if pid not in profiles or profiles[pid].execution_mode != "real":
        raise invalid("Use a configured real profile.")
    budgets = _budgets(budgets)
    artifact = None
    examples = load_examples(template, lines, labeled=labeled)

    passed = []
    review_rows = []
    exceptions = {"hold": [], "reject": []}
    gates: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    config = None
    held_scored = held_errors = 0
    seen_head = False
    # Use single-request evaluation so preflight failures cannot trigger batch prefetch.
    for number, request, label in examples:
        item = evaluate(request, profiles, **checks)["results"][0]
        prov = item["provenance"]
        identity = {k: prov[k] for k in ("effective_config_digest", "criterion_digest", "policy_digest")}
        if config is not None and identity != config:
            raise invalid("Replay configuration changed. Run again with one fixed profile.")
        config = identity
        gate = item["acceptance"]["status"]
        gates[gate] += 1
        reasons.update(item["acceptance"]["reason_codes"])
        prediction = item["prediction"]
        if prediction is not None:
            head = prov["diagnostics"].get("artifact_id") or prov["validation"]["artifact_id"]
            if seen_head and head != artifact:
                raise invalid("Promoted artifact changed during replay.")
            artifact = head
            seen_head = True
        if not labeled and gate in exceptions:
            exceptions[gate].append(number)
        if labeled and gate == "hold" and prediction is not None:
            held_scored += 1
            held_errors += prediction["selected"] != label
        if gate == "pass":
            passed.append((prediction["margin"], labeled and prediction["selected"] != label))
            if not labeled:
                review_rows.append((prediction["margin"], number))
    report = {
        "engine_version": ENGINE_VERSION, "profile_id": pid, "scope_id": template["scope_id"],
        "criterion_id": template["criteria"][0]["id"], "identity": config, "artifact_id": artifact,
        "rows": len(examples), "gates": {g: gates[g] for g in ("pass", "hold", "reject")},
        "reasons": dict(reasons), "ranking": "ascending_margin_among_passes_whole_ties",
    }
    curve = review_curve(passed, budgets)
    if labeled:
        return {**report, "scored_holds": held_scored, "errors_among_scored_holds": held_errors,
                "errors_among_passes": sum(wrong for _, wrong in passed), "curve": curve}
    count = curve[0]["review"] if curve else 0
    return {**report, "budget_percent": budgets[0], "review": count,
            "review_lines": [number for _, number in sorted(review_rows)[:count]],
            "hold_lines": exceptions["hold"], "reject_lines": exceptions["reject"]}


def replay(template: dict, lines: Iterable[bytes], profiles: dict[str, Profile],
           budgets: Iterable[int], **checks) -> dict[str, Any]:
    """Measure held-out labels without emitting texts or identifiers."""
    return _score(template, lines, profiles, budgets, labeled=True, checks=checks)


def queue(template: dict, lines: Iterable[bytes], profiles: dict[str, Profile],
          review_percent: int, **checks) -> dict[str, Any]:
    """Select additional reviews by one-based JSONL line number. Ignore any supplied labels."""
    return _score(template, lines, profiles, [review_percent], labeled=False, checks=checks)
