"""Score frozen passage choices after selection. No title-only fallback counts as a reread.

The pair population weights every eligible paragraph equally. The uniform control
instead chooses within each article, so a longer story gets no extra weight.
"""
from __future__ import annotations

from collections import Counter
from itertools import groupby
from math import fsum, isfinite

from trials.verify_data import OPTIONS
from trials.verify_grid import BUDGET

EVENTS = ("gain", "loss", "wrong_to_wrong", "same")


def _event(title, new, tag):
    if title == new:
        return "same"
    if new == tag:
        return "gain"
    return "loss" if title == tag else "wrong_to_wrong"


def _auc(scores, outcomes):
    """Probability a positive outscores a negative, counting ties as half wins."""
    positive = negative = wins = 0
    for _, group in groupby(sorted(zip(scores, outcomes, strict=True)), key=lambda pair: pair[0]):
        flags = [flag for _, flag in group]
        p = sum(flags)
        q = len(flags) - p
        wins += p * (negative + q/2)
        positive += p
        negative += q
    return wins / (positive * negative) if positive and negative else None


def _summary(counts, n, title_hits=None):
    values = {k: counts[k] for k in EVENTS}
    values["switch"] = values["gain"] + values["loss"] + values["wrong_to_wrong"]
    net = values["gain"] - values["loss"]
    result = dict(n=n, **values, net=net, rates={k: v/n if n else None for k, v in values.items()})
    if title_hits is not None:
        result["hits"] = title_hits + net
    return result


def diagnostics(labels, grid, paths):
    """Evaluate audited rows. Method counts cover selected passages, hits cover the whole cohort.

    same_cases keeps a policy's article IDs fixed while varying paragraph choice.
    Random counts are expectations. Undefined AUC and empty rates return None.
    Hindsight shows the best result with up to the budget and with every feasible slot used.
    """
    if not labels or labels.keys() != grid.keys():
        raise ValueError("Expected the same nonempty sample for tags and alternatives.")
    names = tuple(OPTIONS)
    choices = {}
    for i, rows in grid.items():
        if 0 not in rows or labels[i] not in OPTIONS:
            raise ValueError("Every story needs its title decision and a known section.")
        for line, (_, _, weights, _) in rows.items():
            choices[i, line] = names[weights.index(max(weights))]

    title_hits = sum(choices[i, 0] == tag for i, tag in labels.items())
    lines = {i: sorted(line for line in rows if line) for i, rows in grid.items() if len(rows) > 1}
    events = {(i, line): _event(choices[i, 0], choices[i, line], labels[i]) for i in lines for line in lines[i]}
    pairs = _summary(Counter(events.values()), len(events))
    switch = [e != "same" for e in events.values()]
    gain = [e == "gain" for e in events.values()]
    auc = {}
    policies = {"first": {i: lines[i][0] for i in lines}}
    for method in "DCG":
        scores = paths[method]["scores"]
        if any(set(scores.get(i, {})) != set(candidates) for i, candidates in lines.items()):
            raise ValueError("Every eligible paragraph needs a pre-read score.")
        values = [scores[i][line] for i, line in events]
        if not all(map(isfinite, values)):
            raise ValueError("Expected finite pre-read scores.")
        auc[method] = dict(switch=_auc(values, switch), gain=_auc(values, gain))
        # Lines are in ascending source order, so a tie uses the earliest line.
        policies[method] = {i: max(lines[i], key=scores[i].__getitem__) for i in lines}

    def score(ids, policy):
        return _summary(Counter(events[i, policy[i]] for i in ids), len(ids), title_hits)

    def uniform(ids, reads):
        # A fixed-size sample includes each eligible story with probability reads / len(ids).
        counts = Counter()
        if ids:
            for event in EVENTS:
                counts[event] = reads / len(ids) * fsum(by_story[i][event] / len(lines[i]) for i in ids)
        return _summary(counts, reads, title_hits)

    by_story = {i: Counter(events[i, line] for line in candidates) for i, candidates in lines.items()}
    methods, same_cases = {}, {}
    for method in "TAMDCG":
        path = paths[method]
        selected = path["selected"]
        if (path["choices"].keys() != labels.keys() or not selected.keys() <= labels.keys()
                or any(choices.get((i, selected.get(i, 0))) != path["choices"][i] for i in labels)):
            raise ValueError("Recorded choices must match the selected lines in the audited grid.")
        ids = [i for i in selected if selected[i]]
        methods[method] = score(ids, selected)
        if method != "T":
            same_cases[method] = {key: score(ids, policy) for key, policy in policies.items()}
            same_cases[method]["random"] = uniform(ids, len(ids))

    # An oracle can gain at most one match per story, even with several helpful paragraphs.
    reads = min(BUDGET, len(lines))
    fixable = sum(bool(c["gain"]) for c in by_story.values())
    unavoidable = sum(by_story[i]["loss"] == len(lines[i]) for i in lines)
    upper = title_hits + min(reads, fixable)
    hindsight = dict(budget=BUDGET, title_hits=title_hits, fixable_stories=fixable, hits=upper,
                     exact_hits=upper-max(0, reads-(len(lines)-unavoidable)))
    return dict(pairs=pairs, auc=auc, methods=methods, same_cases=same_cases,
                random_fixed=uniform(lines, reads), hindsight=hindsight)
