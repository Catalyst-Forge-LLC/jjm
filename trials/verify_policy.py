"""Estimate switches, net benefit and review risk using only the calibration years."""
from __future__ import annotations

from collections import Counter
from math import exp
from time import perf_counter_ns

from trials.verify_data import OPTIONS
from trials.verify_grid import BUDGET
from trials.verify_work import orders, priority_ids
from trials.news_timing import BELOW

METHODS = {"T": "Titles only", "A": "Previous selector", "M": "Close calls and leads",
           "D": "Strongest challenge", "C": "Predicted change", "G": "Predicted gain"}
KEYS = list(OPTIONS)


def ranked(weights):
    return sorted(range(len(weights)), key=weights.__getitem__, reverse=True)


def gap(weights):
    first, second = ranked(weights)[:2]
    return weights[first]-weights[second]


def choice(weights):
    return KEYS[ranked(weights)[0]]


def features(title, small, candidate, position):
    """No candidate JEV output, label or metadata is available here."""
    first, second = ranked(title)[:2]
    rival = max(candidate[j] for j in range(len(title)) if j != first)
    challenge = rival - candidate[first]
    return [title[first], gap(title), gap(small), small[first], candidate[first], rival, gap(candidate),
            int(ranked(small)[0] != first), int(challenge > 0), candidate[second], challenge,
            (1-gap(title))*challenge, (1-gap(title))*max(0, challenge), position/5]


def review_features(first, last):
    return [max(first), gap(first), max(last), gap(last), int(choice(first) != choice(last)),
            gap(last)-gap(first), *(int(choice(last) == c) for c in KEYS)]


def probability(model, x):
    """Read the saved coefficients without fitting or loading a pickle."""
    logits = [b + sum(v*w for v, w in zip(x, row, strict=True))
              for row, b in zip(model["coef"], model["intercept"], strict=True)]
    if len(model["classes"]) == 2:
        logits.insert(0, 0.0)
    scale = max(logits)
    values = [exp(v-scale) for v in logits]
    return {key: v/sum(values) for key, v in zip(model["classes"], values, strict=True)}


def fit(x, y):
    from sklearn.linear_model import LogisticRegression

    if len(set(y)) == 1:
        return dict(classes=[y[0]], coef=[[0]*len(x[0])], intercept=[0.0], counts=dict(Counter(y)))
    model = LogisticRegression(C=1, max_iter=1000, solver="lbfgs").fit(x, y)
    if max(model.n_iter_) >= 1000:
        raise ValueError("Calibration did not converge")
    saved = dict(classes=model.classes_.tolist(), coef=model.coef_.tolist(),
                 intercept=model.intercept_.tolist(), counts=dict(Counter(y)))
    for row, result in zip(x, model.predict_proba(x), strict=True):
        check = probability(saved, row)
        if any(abs(check[c]-p) > 1e-10 for c, p in zip(saved["classes"], result, strict=True)):
            raise ValueError("Saved probabilities failed the calibration check")
    return saved


def calibrate(labels, grid, local):
    if grid.keys() != labels.keys() or local.keys() != labels.keys():
        raise ValueError("Calibration rows must match exactly")
    x, switch, effect, review, misses = [], [], [], [], []
    for i, label in labels.items():
        title = grid[i][0][2]
        old = choice(title)
        for pos, (line, row) in enumerate(sorted(grid[i].items())):
            output = row[2]
            new = choice(output)
            review.append(review_features(title, output))
            misses.append("wrong" if new != label else "right")
            if line:
                x.append(features(title, local[i][0][2], local[i][line][2], pos))
                switch.append("change" if new != old else "same")
                effect.append("gain" if old != label == new else "loss" if old == label != new else "neither")
    return dict(change=fit(x, switch), gain=fit(x, effect), risk=fit(review, misses))


def score(method, models, title, small, passage, pos):
    if method == "D":
        lead = ranked(title)[0]
        return max(v for j, v in enumerate(passage) if j != lead) - passage[lead]
    x = features(title, small, passage, pos)
    if method == "C":
        return probability(models["change"], x).get("change", 0.0)
    if method == "G":
        distribution = probability(models["gain"], x)
        return distribution.get("gain", 0.0)-distribution.get("loss", 0.0)
    raise ValueError("Unknown passage policy")


def choose(method, titles, local, models, budget=BUDGET):
    """Return line 0 for unopened titles, and separately count all bodies inspected.

    Selection consumes only the initial JEV weights and local features. A never
    sees a JEV title, and M uses only availability and the first source line.
    """
    chosen = dict.fromkeys(local, 0)
    scores = {}
    if method == "T":
        return chosen, set(), scores
    if method == "A":
        opened = {i for i, rows in local.items() if max(rows[0][2]) < BELOW}
        for i in opened:
            a, b = ranked(local[i][0][2])[:2]
            gaps = {line: abs(r[2][a]-r[2][b]) for line, r in local[i].items() if line}
            if gaps:
                chosen[i] = min(gaps, key=lambda line: (-gaps[line], line))
        return chosen, opened, scores
    if method == "M":
        close = sorted((i for i, rows in local.items() if len(rows) > 1), key=lambda i: (gap(titles[i]), i))
        for i in close[:budget]:
            chosen[i] = min(line for line in local[i] if line)
        return chosen, set(close[:budget]), scores
    if method not in ("D", "C", "G"):
        raise ValueError("Unknown method")
    best = {}
    for i, rows in local.items():
        lines = sorted(line for line in rows if line)
        if not lines:
            continue
        scores[i] = {line: score(method, models, titles[i], rows[0][2], rows[line][2], pos)
                     for pos, line in enumerate(lines, 1)}
        best[i] = min(lines, key=lambda line: (-scores[i][line], line))
    for i in sorted(best, key=lambda i: (-scores[i][best[i]], i))[:budget]:
        chosen[i] = best[i]
    return chosen, set(local), scores


def review(models, titles, answers):
    risks = {i: probability(models["risk"], review_features(titles[i], w)).get("wrong", 0.0)
             for i, w in answers.items()}
    ranking = orders({i: gap(w) for i, w in answers.items()}, risks, priority_ids(answers))
    return risks, ranking


def policy(method, grid, local, models, extraction_ns):
    """Apply one fixed policy to a matrix of potential outcomes. No reference labels."""
    start = perf_counter_ns()
    titles = {i: r[0][2] for i, r in grid.items()} if method != "A" else {}
    selected, opened, scores = choose(method, titles, local, models)
    answers = {i: grid[i][line][2] for i, line in selected.items()}
    risks, ranking = review(models, titles or answers, answers)
    policy_ns = perf_counter_ns()-start
    calls = len(answers)
    jev_ns = sum(grid[i][line][3] for i, line in selected.items())
    if method not in ("A", "T"):
        # Secondary inference was in addition to a paid initial prediction.
        jev_ns += sum(grid[i][0][3] for i, line in selected.items() if line)
        calls += sum(bool(line) for line in selected.values())
    cpu_ns = 0
    if method in ("A", "G", "C", "D"):
        cpu_ns = sum(r[3] for i, rows in local.items() for line, r in rows.items()
                     if (line == 0 and method != "D") or (line and i in opened))
    read_ns = sum(extraction_ns[i] for i in opened)
    return dict(selected=selected, opened=opened, scores=scores, risks=risks, ranking=ranking,
                choices={i: choice(w) for i, w in answers.items()}, calls=calls,
                time_ns=dict(jev=jev_ns, local=cpu_ns, acquisition=read_ns, policy=policy_ns))
