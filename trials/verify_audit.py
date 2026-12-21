"""Validate the two complete verification logs before using or comparing decisions.

The returned maps preserve each original [row, line, weights, elapsed_ns] list.
Slot zero is the title. Other keys are source line numbers, not passage ranks.
"""
from __future__ import annotations

from jjm.adapters.base import SUM_TOLERANCE
from jjm.compile import RENDERING_DIGEST
from trials import verify_grid as grid
from trials.verify_data import OPTIONS, PLAN

GROUPS = ("calibration", "test")
# Frozen unique inputs and post-holdout rows. verify_local.inputs drops all
# copies of four duplicated lead records before the stratified 20% holdout.
FIT_COUNTS = {"title": (7372, 5897), "passage": (7368, 5894)}


def _positive(x):
    return type(x) is int and x > 0


def _fields(obj, keys):
    if type(obj) is not dict or obj.keys() != set(keys):
        raise ValueError("Missing, unexpected or failed verification record")


def _array(rows, count):
    if type(rows) is not list or len(rows) != count:
        raise ValueError(f"Expected an array of length {count}")


def _start(data, manifest, fields, versions):
    grid.verify_inputs(manifest)
    _fields(data, {"manifest", "rendering", "warm_ns", "python", *fields})
    if (manifest["plan"] != PLAN or data["manifest"] != grid.FROZEN or data["rendering"] != RENDERING_DIGEST
            or manifest["plan"]["criterion"]["options"] != [
                {"id": key, "description": label} for key, label in OPTIONS.items()]):
        raise ValueError("Changed sample, renderer or option order")
    if (not _positive(data["warm_ns"]) or
            any(type(data[k]) is not str or not data[k].strip() for k in ("python", *versions))):
        raise ValueError("Missing runtime identity or invalid warm-up time")
    return {group: {r[0]: {} for r in manifest[group]} for group in GROUPS}


def check_row(row, uid, line):
    """The first maximum in frozen option order implies the choice, including ties."""
    _array(row, 4)
    rid, source, weights, ns = row
    if (type(rid) is not int or type(source) is not int or (rid, source) != (uid, line)
            or not _positive(ns)):
        raise ValueError(f"Invalid ID, line or duration for article {uid}, line {line}")
    _array(weights, len(OPTIONS))
    if (not all(type(v) in (int, float) and 0 <= v <= 1 for v in weights)
            or abs(sum(weights) - 1) > SUM_TOLERANCE):
        raise ValueError(f"Invalid weights for article {uid}, line {line}")
    return row


def audit_grid(data, manifest):
    index = _start(data, manifest, ("model", "version", "system", "runs"), ("version", "system"))
    if data["model"] != grid.DIGEST:
        raise ValueError("Wrong pinned model")
    schedule = list(grid.schedule(manifest))
    _array(data["runs"], len(schedule))
    for run, (group, slot, pairs) in zip(data["runs"], schedule, strict=True):
        _fields(run, ("group", "slot", "rows", "ns"))
        if type(run["slot"]) is not int or (run["group"], run["slot"]) != (group, slot):
            raise ValueError("Unexpected group or pass order")
        _array(run["rows"], len(pairs))
        for row, (uid, line) in zip(run["rows"], pairs, strict=True):
            index[group][uid][line] = check_row(row, uid, line)
        if not _positive(run["ns"]) or run["ns"] != sum(r[3] for r in run["rows"]):
            raise ValueError("Pass duration must equal the sum of timed calls")
    return index


def audit_local(data, manifest):
    index = _start(data, manifest, ("sklearn", "fits", *GROUPS), ("sklearn",))
    _fields(data["fits"], FIT_COUNTS)
    for name, expected in FIT_COUNTS.items():
        fit = data["fits"][name]
        _fields(fit, ("ns", "available", "fitted"))
        if not all(map(_positive, fit.values())) or (fit["available"], fit["fitted"]) != expected:
            raise ValueError(f"Invalid {name} classifier fit")
    for group in GROUPS:
        _array(data[group], len(manifest[group]))
        for item, article in zip(data[group], manifest[group], strict=True):
            _array(item, 3)
            uid, extraction_ns, rows = item
            if type(uid) is not int or uid != article[0] or not _positive(extraction_ns):
                raise ValueError("Wrong article order or invalid extraction time")
            lines = [0] + [line for line, _ in article[4]]
            _array(rows, len(lines))
            for row, line in zip(rows, lines, strict=True):
                index[group][uid][line] = check_row(row, uid, line)
    return index
