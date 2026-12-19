"""Paired evaluation on one complete CSV. Rank each system independently."""
from __future__ import annotations

from itertools import combinations

from jjm import ENGINE_VERSION
from jjm.replay import review_curve


def comparison(args, rows, columns):
    models = []
    for j, (name, _, _) in enumerate(args.model):
        results = [row.series[j] for row in rows]
        order = sorted(range(len(rows)), key=lambda i: (results[i][1], rows[i].line))
        scored = [(gap, pred != row.actual) for (pred, gap), row in zip(results, rows)]
        curve = review_curve(scored, range(101))
        models.append({
            "name": name.strip(), "results": results, "order": order,
            "errors": curve[0]["remaining_errors"],
            "curve": [{key: point[key] for key in ("review", "errors_in_review", "remaining_errors")}
                      for point in curve],
        })
    baseline = next((i for i, (_, pred, _) in enumerate(args.model)
                     if args.jjm_baseline and pred.casefold() == args.jjm_baseline.casefold()), None)
    return {
        **({"baseline": baseline} if baseline is not None else {}),
        "engine": ENGINE_VERSION, "title": args.title, "budget": args.review_percent,
        **({"checkContext": args.check_context.strip()} if args.check_context else {}),
        **({"checks": [row.check_answer for row in rows]} if args.check_answer else {}),
        "columns": columns, "includesText": args.include_text, "models": models,
        "rows": [[r.line, r.actual, r.segment] + ([r.text] if args.include_text else []) for r in rows],
    }


def summary(data):
    rows, models, budget = data["rows"], data["models"], data["budget"]
    pairs = []
    for a, b in combinations(models, 2):
        counts = [0, 0, 0, 0]
        disagree = same_error = 0
        for (_, label, *_), (first, _), (second, _) in zip(rows, a["results"], b["results"], strict=True):
            counts[2 * (first != label) + (second != label)] += 1
            disagree += first != second
            same_error += first == second and first != label
        pairs.append({"a": a["name"], "b": b["name"], "both_correct": counts[0],
                      "a_only": counts[1], "b_only": counts[2], "both_wrong": counts[3],
                      "disagreements": disagree, "same_error": same_error})
    return {
        "scored": len(rows), "includes_text": data["includesText"], "budget_percent": budget,
        "models": [{"name": m["name"], "errors": m["errors"], "accuracy": 1 - m["errors"]/len(rows),
                    **m["curve"][budget]} for m in models],
        "pairs": pairs,
    }
