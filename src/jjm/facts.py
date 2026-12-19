"""Exact checks for controlled English logs. Consume the whole record or decline the check."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Context, Decimal, localcontext

VERSION = "log-1"
NAME = r"[A-Z][A-Za-z0-9_-]{0,31}(?: [A-Z][A-Za-z0-9_-]{0,31}){0,4}"
POINT = (r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?"
         r"(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)")
TIME = re.compile(fr"({NAME}) occurred (?:(before|after) ({NAME})|at ({POINT}))\.", re.ASCII)
NUMBER = r"-?(?:0|[1-9][0-9]{0,15})(?:\.[0-9]{1,9})?"
AMOUNT = re.compile(fr"({NAME})(?: and ({NAME}) together)? logged "
                    fr"(?:(exactly|at least|at most|more than|less than) )?({NUMBER}) ([a-zA-Z][a-zA-Z0-9/_-]{{0,15}})\.")


class InvalidLog(ValueError):
    pass


def _answer(kind, truth, basis):
    selected = "not_observable" if truth is None else ("supported" if truth else "contradicted")
    return {"kind": kind, "selected": selected, "basis": basis}


def _point(value):
    if value.endswith("-00:00"):
        raise InvalidLog("unknown_offset")
    # Python 3.10 requires exactly 3 or 6 fractional digits.
    value = re.sub(r"\.([0-9]+)", lambda m: "." + m[1].ljust(6, "0"), value)
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def _time(lines, query):
    # A timestamp denotes an exact instant. Equal instants form one graph node.
    anchors = {}
    edges = []
    names = set()
    for line in lines:
        item = TIME.fullmatch(line)
        if not item:
            raise InvalidLog("unparsed_record")
        a, op, b, stamp = item.groups()
        names.add(a)
        if stamp:
            point = _point(stamp)
            if anchors.setdefault(a, point) != point:
                raise InvalidLog("conflicting_timestamps")
        else:
            names.add(b)
            edges.append((a, b) if op == "before" else (b, a))

    def node(name):
        return anchors.get(name, name)

    # Adjacent timestamp edges suffice for the transitive closure.
    nodes = {node(key) for key in names}
    timeline = sorted(set(anchors.values()))
    reach = {key: set() for key in nodes}
    for a, b in edges:
        reach[node(a)].add(node(b))
    for a, b in zip(timeline, timeline[1:]):
        reach[a].add(b)
    for via in nodes:
        for targets in reach.values():
            if via in targets:
                targets.update(reach[via])
    if any(key in after for key, after in reach.items()):
        raise InvalidLog("inconsistent_order")

    a, op, b, stamp = query.groups()
    if stamp:
        target = _point(stamp)
        if a in anchors:
            return _answer("time", anchors[a] == target, "exact_instant")
        for instant in timeline:
            if ((target <= instant and node(a) in reach[instant])
                    or (target >= instant and instant in reach.get(node(a), ()))):
                return _answer("time", False, "outside_time_bounds")
        return _answer("time", None, "time_not_fixed")
    x, y = (a, b) if op == "before" else (b, a)
    if x not in names or y not in names:
        return _answer("time", None, "missing_event")
    if node(x) == node(y):
        return _answer("time", False, "same_instant")
    if node(y) in reach[node(x)]:
        return _answer("time", True, "order_established")
    if node(x) in reach[node(y)]:
        return _answer("time", False, "reverse_order")
    return _answer("time", None, "order_not_established")


def _quantity(lines, query):
    bounds = {}
    for line in lines:
        item = AMOUNT.fullmatch(line)
        if not item:
            raise InvalidLog("unparsed_record")
        name, second, op, raw, unit = item.groups()
        if second or op in ("more than", "less than"):
            raise InvalidLog("unsupported_bound")
        lo, hi, previous = bounds.get(name, (Decimal("-Infinity"), Decimal("Infinity"), unit))
        if previous != unit:
            raise InvalidLog("conflicting_units")
        value = Decimal(raw)
        if op != "at most":
            lo = max(lo, value)
        if op != "at least":
            hi = min(hi, value)
        if lo > hi:
            raise InvalidLog("conflicting_bounds")
        bounds[name] = lo, hi, unit

    first, second, op, raw, unit = query.groups()
    if first == second:
        raise InvalidLog("duplicate_summand")
    lo = hi = Decimal(0)
    for name in ([first, second] if second else [first]):
        if name not in bounds:
            return _answer("quantity", None, "missing_quantity")
        lower, upper, actual = bounds[name]
        if actual != unit:
            return _answer("quantity", None, "different_units")
        lo += lower
        hi += upper
    target = Decimal(raw)
    yes, no = {
        "at least": (lo >= target, hi < target),
        "at most": (hi <= target, lo > target),
        "more than": (lo > target, hi <= target),
        "less than": (hi < target, lo >= target),
        "exactly": (lo == hi == target, target < lo or target > hi),
    }[op or "exactly"]
    result = _answer("quantity", True if yes else (False if no else None),
                     "exact_amount" if lo == hi else "interval")
    result.update(lower=str(lo) if lo.is_finite() else None, upper=str(hi) if hi.is_finite() else None,
                  operation=op or "exactly", target=raw, unit=unit)
    return result


def verify_facts(state: dict, question: str) -> dict:
    """Only atomic, complete, homogeneous logs are eligible. Never guess from a matching substring."""
    try:
        record = state["content"]
        if state["evidence"] or not isinstance(record, str) or len(record) > 16384:
            raise InvalidLog("unsupported_state")
        lines = re.split(r"(?<=\.)[ \t\r\n]+", record.strip())
        if len(lines) > 64:
            raise InvalidLog("too_many_statements")
        if query := TIME.fullmatch(question):
            return _time(lines, query)
        if query := AMOUNT.fullmatch(question):
            # At most two signed terms, each with 16 integer and 9 fractional digits.
            with localcontext(Context(prec=28)):
                return _quantity(lines, query)
        raise InvalidLog("unsupported_claim")
    except InvalidLog as exc:
        reason = str(exc)
    except (ValueError, OverflowError):
        reason = "invalid_timestamp"
    return {"kind": "unverified", "selected": None, "basis": reason}
