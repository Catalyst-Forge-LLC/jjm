"""Audit the evidence selection measurements and export text-free matched decisions."""
from __future__ import annotations

import csv
import io
from collections import defaultdict

from trials.desk_scores import positive, queue, weight
from trials.evidence_data import LIMIT, N, PLAN, fingerprint, order
from trials.evidence_run import Decision, PASSES, random_line
from trials.news_timing import BELOW, OPTIONS
from trials.paired import DIGEST


def check_decision(m, uid, row, lines):
    if (not positive(row.uid) or row.uid != uid or row.choice not in OPTIONS
            or not weight(row.top) or not weight(row.margin) or row.margin > row.top
            or type(row.line) is not int or type(row.calls) is not int
            or not positive(row.elapsed_ns) or not positive(row.selection_ns)
            or row.selection_ns > row.elapsed_ns):
        raise ValueError("Invalid timed decision")
    if m in "PFAR":
        if (row.first not in OPTIONS or row.second not in OPTIONS or row.first == row.second
                or not weight(row.primary) or not weight(row.primary_margin)
                or row.primary < row.primary_margin):
            raise ValueError("Invalid title decision")
    elif any(v is not None for v in row[5:9]):
        raise ValueError("Unexpected title classifier")
    opened = m in "LPX" or (m in "AFR" and row.primary < BELOW)
    if not opened:
        expected = 0
    elif m == "X":
        expected = random_line(uid, lines)
    elif m in "LF":
        expected = lines[0]
    else:
        if len(row.gaps) != len(lines) or not all(map(weight, row.gaps)):
            raise ValueError("Missing or invalid candidate scores")
        expected = lines[row.gaps.index(max(row.gaps))]
    if not isinstance(row.gaps, list) or row.gaps and (not opened or m not in "PAR"):
        raise ValueError("Unexpected candidate scores")
    if row.line != expected or row.calls != int(m != "R" or opened):
        raise ValueError("Evidence selection or call count inconsistent with policy")
    if not row.calls and (row.choice, row.top, row.margin) != (row.first, row.primary, row.primary_margin):
        raise ValueError("Kept decision differs from title classifier")


def audit(data, manifest):
    if (manifest["plan"] != PLAN or data["manifest"] != fingerprint(manifest)
            or data["model"] != DIGEST or not data["ollama"] or not positive(data["warm_ns"])
            or any(not positive(data["fits"][key]["ns"]) or not positive(data["fits"][key]["fitted"])
                   or data["fits"][key]["fitted"] != 3677
                   for key in ("cpu", "passage"))):
        raise ValueError("Invalid manifest, fit or runtime identity")
    labels = {i: y for i, y, *_ in manifest["sample"]}
    lines = {row[0]: [line for line, _ in row[4]] for row in manifest["sample"]}
    if (len(labels) != len(manifest["sample"]) or len(labels) != N
            or any(not positive(i) or y not in OPTIONS or not 1 <= len(lines[i]) <= LIMIT
                   or lines[i] != sorted(set(lines[i])) for i, y in labels.items())):
        raise ValueError("Invalid evidence sample")
    if len(data["runs"]) != len(PASSES):
        raise ValueError("Missing or extra passes")

    titles, scores = {}, {}
    runs = defaultdict(list)
    for (rnd, method), run in zip(PASSES, data["runs"], strict=True):
        if ("failure" in run or type(run["round"]) is not int
                or (run["round"], run["method"]) != (rnd, method)
                or not positive(run["ns"]) or not positive(run["queue_ns"])
                or len(run["rows"]) != N):
            raise ValueError("Failed, incomplete or reordered batch")
        predictions = {}
        for i, values in zip(order(rnd, labels), run["rows"], strict=True):
            row = Decision(*values)
            check_decision(method, i, row, lines[i])
            if row.first and titles.setdefault(i, row[5:9]) != row[5:9]:
                raise ValueError("Title classifier changed across runs")
            if row.gaps and scores.setdefault(i, row.gaps) != row.gaps:
                raise ValueError("Ranking changed across runs")
            predictions[i] = row
        if sum(r.elapsed_ns for r in predictions.values()) + run["queue_ns"] > run["ns"]:
            raise ValueError("Impossible serial duration")
        if queue(predictions) != run["queue"]:
            raise ValueError("Review order changed")
        runs[method].append(predictions)
    return labels, runs


def paired_csv(data, manifest):
    labels, methods = audit(data, manifest)
    anchors = {row[0]: dict(row[4]) for row in manifest["sample"]}
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["archive_row", "round", "method", "tag", "choice", "jev_calls", "title_first",
                  "title_second", "title_top", "title_margin", "body_opened", "source_line",
                  "passage_sha256", "candidates_scored", "margin", "top", "review_rank",
                  "selection_ns", "elapsed_ns"])
    for rnd, m in PASSES:
        rows = methods[m][rnd]
        ranks = {uid: k for k, uid in enumerate(queue(rows), 1)}
        for i, y in labels.items():
            r = rows[i]
            out.writerow([i, rnd+1, m, y, r.choice, r.calls, r.first, r.second, r.primary,
                          r.primary_margin, int(bool(r.line)), r.line or None, anchors[i].get(r.line),
                          len(r.gaps), r.margin, r.top, ranks[i], r.selection_ns, r.elapsed_ns])
    return buf.getvalue()
