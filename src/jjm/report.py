"""One CSV to an offline review experiment. Only the selected text reaches the model."""
from __future__ import annotations

import csv
import json
import math
import re
import unicodedata
import warnings
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib.resources import files
from pathlib import Path

from jjm import ENGINE_VERSION, errors
from jjm.replay import invalid, review_curve

TEXT = {"text", "message", "ticket", "description", "body", "content", "subject", "utterance", "query"}
LABEL = {"label", "team", "category", "intent", "outcome", "target", "class", "destination", "actual"}
SETTINGS = {"ngram_range": [1, 2], "min_df": 1, "max_features": 60_000, "C": 4.0, "max_iter": 1000}


@dataclass
class Row:
    line: int
    text: str
    actual: str
    group: str
    time: datetime | None
    predicted: str = ""
    margin: float = 0.0
    series: tuple[tuple[str, float], ...] = ()
    segment: str = ""
    check_answer: str = ""


def _column(names, explicit, choices, option):
    matches = [i for i, key in enumerate(names) if key in ({explicit.casefold()} if explicit else choices)]
    if len(matches) != 1:
        raise invalid(f"Cannot identify one {option} column. Use --{option} with its exact header.")
    return matches[0]


def _columns(header, args):
    names = [v.strip().casefold() for v in header]
    if not all(names) or len(names) != len(set(names)):
        raise invalid("Give each CSV column a nonempty, unique header.")
    selected = {"label": _column(names, args.label, LABEL, "label")}
    if not (args.prediction or args.model) or args.text or args.include_text:
        selected["text"] = _column(names, args.text, TEXT, "text")
    for i, (_, prediction, score) in enumerate(args.model or []):
        selected[f"prediction_{i}"] = _column(names, prediction, set(), "model")
        selected[f"score_{i}"] = _column(names, score, set(), "model")
    for key in ("time", "group", "prediction", "margin", "slice", "check_answer"):
        if getattr(args, key):
            selected[key] = _column(names, getattr(args, key), set(), key)
    if len(set(selected.values())) != len(selected):
        raise invalid("Select different columns for each role to avoid leaking the answer.")
    return selected


def _parse_time(value, line):
    try:
        dt = datetime.fromisoformat(value.removesuffix("Z") + ("+00:00" if value.endswith("Z") else ""))
        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, OverflowError):
        raise invalid(f"Line {line} needs an ISO date or timestamp, such as 2026-10-09.") from None


def _score(value, line):
    try:
        score = float(value)
    except ValueError:
        score = math.nan
    if not 0 <= score <= 1:
        raise invalid(f"Line {line} needs a finite score from 0 to 1. Lower scores go first.")
    return score


def _read(args):
    if args.jjm_baseline is not None and (not args.check_answer or not args.model or
                                          args.jjm_baseline.casefold() not in {p.casefold() for _, p, _ in args.model[1:]}):
        raise invalid("--jjm-baseline needs --check-answer and a prediction column from a later --model.")
    if args.check_context is not None and (not args.check_answer or not args.check_context.strip()):
        raise invalid("Supply --check-answer and a nonempty explanation with --check-context.")
    if args.model:
        if args.prediction or args.margin or args.group or args.time:
            raise invalid("Use --model separately from --prediction, --margin, --group and --time.")
        if any(not field.strip() for _, pred, score in args.model for field in (pred, score)):
            raise invalid("Each --model needs a prediction and a score column.")
        names = [m[0].strip().casefold() for m in args.model]
        if len(names) < 2 or len(set(names)) != len(names) or any(not k or len(k) > 80 for k in names):
            raise invalid("Repeat --model for two or more distinct names up to 80 characters each.")
    elif args.check_answer is not None:
        raise invalid("--check-answer requires --model.")
    elif args.slice is not None:
        raise invalid("--slice requires --model.")
    if not 0 <= args.review_percent <= 100:
        raise invalid("Use --review-percent from 0 through 100.")
    if any(getattr(args, key) is not None and not getattr(args, key).strip()
           for key in ("text", "label", "time", "group", "prediction", "margin", "slice", "check_answer")):
        raise invalid("Column names cannot be blank.")
    if (args.prediction is None) != (args.margin is None):
        raise invalid("Supply --prediction and --margin together to audit an existing model.")
    if args.prediction and (args.time or args.group):
        raise invalid("--group and --time apply only when fitting the local classifier.")
    rows, notes = [], []
    try:
        with Path(args.csv).open(encoding="utf-8-sig", newline="") as source:
            # Choose by the header only. Commas in free-form messages are common.
            header_line = source.readline()
            if not header_line.strip():
                raise invalid("Start the CSV with column headers, such as message,label.")
            source.seek(0)
            delim = max(",;\t", key=lambda d: len(next(csv.reader([header_line], delimiter=d))))
            reader = csv.reader(source, delimiter=delim, strict=True)
            header = next(reader)
            selected = _columns(header, args)
            if not args.prediction and not args.model and not args.time and any(
                v.strip().casefold() in {"date", "created_at", "timestamp"} for v in header
            ):
                notes.append("A date column was detected. Use --time to test later messages against earlier ones.")
            while True:
                line = reader.line_num + 1
                fields = next(reader, None)
                if fields is None:
                    break
                if not fields:
                    continue
                if len(fields) != len(header):
                    raise invalid(f"Line {line} has {len(fields)} fields. Expected {len(header)}. Check quoting.")
                values = {k: fields[i].strip() for k, i in selected.items()}
                for key, value in values.items():
                    if not value or "\x00" in value:
                        raise invalid(f"Line {line} needs a nonempty {key} value.")
                row = Row(line, values.get("text", ""), values["label"], values.get("group", ""),
                          _parse_time(values["time"], line) if args.time else None)
                if args.prediction:
                    row.predicted = values["prediction"]
                    row.margin = _score(values["margin"], line)
                if args.model:
                    row.series = tuple((values[f"prediction_{i}"], _score(values[f"score_{i}"], line))
                                       for i in range(len(args.model)))
                    row.segment = values.get("slice", "")
                    row.check_answer = values.get("check_answer", "")
                rows.append(row)
    except UnicodeError:
        raise invalid("Save the CSV as UTF-8 and try again.") from None
    except csv.Error:
        raise invalid("Malformed CSV or oversized field. Check quoting and field lengths.") from None
    except OSError as exc:
        raise invalid(f"Cannot open the CSV. {exc.strerror}.") from None
    if not rows:
        raise invalid("The CSV needs data below the header.")
    labels = {r.actual for r in rows} | {r.predicted for r in rows if r.predicted}
    labels.update(predicted for row in rows for predicted, _ in row.series)
    labels.update(row.check_answer for row in rows if row.check_answer)
    if args.slice and (len({row.segment for row in rows}) > 100 or any(len(row.segment) > 120 for row in rows)):
        raise invalid("Choose a slice with at most 100 groups and names up to 120 characters.")
    if len(labels) > 26 or max(map(len, labels)) > 120:
        raise invalid("Use at most 26 short category names (120 characters each). Check --label.")
    return rows, notes, {k: header[i].strip() for k, i in selected.items()}


def _key(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _groups(rows):
    """Join normalized copies, numeric templates and explicit groups transitively."""
    parent = list(range(len(rows)))
    seen = {}

    def root(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, row in enumerate(rows):
        keys = [("template", re.sub(r"\d+", "#", _key(row.text)))]
        if row.group:
            keys.append(("group", row.group))
        for key in keys:
            parent[root(i)] = root(seen.setdefault(key, i))
    return [root(i) for i in range(len(rows))]


def _prepare(rows, notes):
    unique = {}
    if rows[0].time is not None:
        rows.sort(key=lambda r: r.time)
    for r in rows:
        key = _key(r.text)
        earlier = unique.setdefault(key, r)
        if earlier.actual != r.actual:
            raise invalid(f"Lines {earlier.line} and {r.line} assign different labels to the same text. Resolve them first.")
    if len(rows) != len(unique):
        notes.append(f"Removed {len(rows) - len(unique)} duplicate messages after normalizing case and spacing.")
    if all(_key(r.text) == _key(r.actual) for r in rows):
        raise invalid("Text copies the label. Choose a column available before the decision.")
    if sum(_key(r.text).startswith(_key(r.actual) + ":") for r in rows) >= len(rows) / 2:
        notes.append("Many messages start with their assigned label. Check for answers copied into the text.")
    elif all(re.search(r"(?<!\w)" + re.escape(_key(r.actual)) + r"(?!\w)", _key(r.text)) for r in rows):
        notes.append("Every message contains its category name. Check that it was present before the decision.")
    # Compute groups before dropping duplicates, so a repeated ticket cannot bridge two folds.
    groups = _groups(rows)
    kept = [(r, g) for r, g in zip(rows, groups) if unique[_key(r.text)] is r]
    counts = Counter(r.actual for r, _ in kept)
    if len(counts) < 2 or min(counts.values()) < 3:
        raise invalid("Fitting needs at least two categories with three distinct messages in every category.")
    if min(counts.values()) < 20:
        notes.append("At least one category has fewer than 20 examples. Treat its error rate as exploratory.")
    return [r for r, _ in kept], [g for _, g in kept]


def _splits(rows, groups, notes):
    from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold

    if rows[0].time is not None:
        start = len(rows) * 4 // 5
        while start and rows[start - 1].time == rows[start].time:
            start -= 1
        if not start:
            raise invalid("Timestamp ties leave no earlier training period. Add earlier examples or omit --time.")
        blocked = set(groups[start:])
        train = [i for i in range(start) if groups[i] not in blocked]
        if len(train) < start:
            notes.append(f"Excluded {start - len(train)} earlier rows related to the test period.")
        return [(train, list(range(start, len(rows))))], "Latest 20% by time"

    labels = [r.actual for r in rows]
    n = min(5, min(Counter(labels).values()))
    x = range(len(rows))
    if len(set(groups)) != len(rows):
        notes.append("Linked messages stayed together by group or matching text with numbers removed.")
        n = min(n, len(set(groups)))
        if n < 2:
            raise invalid("All messages belong to one group or numeric template. Add independent examples.")
        splitter = StratifiedGroupKFold(n, shuffle=True, random_state=42)
        return list(splitter.split(x, labels, groups)), f"{n}-fold grouped test"
    splitter = StratifiedKFold(n, shuffle=True, random_state=42)
    return list(splitter.split(x, labels)), f"{n}-fold stratified test"


def _fit(rows, notes):
    try:
        from sklearn.exceptions import ConvergenceWarning
        from threadpoolctl import threadpool_limits

        from jjm.heads.tfidf import classifier, sklearn, vectorizer
    except ImportError:
        raise errors.ExecutionError(errors.BACKEND_UNAVAILABLE,
                                    "Install the text extra or run uv run --extra text jjm report <file.csv>.") from None
    rows, groups = _prepare(rows, notes)
    splits, method = _splits(rows, groups, notes)
    classes = {r.actual for r in rows}
    scored, unseen = [], 0
    for fit, test in splits:
        counts = Counter(rows[i].actual for i in fit)
        if counts.keys() != classes or min(counts.values()) < 2:
            raise invalid("A training split has fewer than two messages for a category. Check dates, groups and rare labels.")
        vector = vectorizer(SETTINGS)
        try:
            x = vector.fit_transform([rows[i].text for i in fit])
        except ValueError:
            raise invalid("No usable words in a training split. Check --text and include words of two or more characters.") from None
        with warnings.catch_warnings(), threadpool_limits(limits=1):
            warnings.simplefilter("error", ConvergenceWarning)
            try:
                model = classifier(SETTINGS).fit(x, [rows[i].actual for i in fit])
            except ConvergenceWarning:
                raise errors.ExecutionError(errors.INTERNAL_ERROR, "Local classifier failed to converge.") from None
            features = vector.transform([rows[i].text for i in test])
            unseen += int((features.getnnz(axis=1) == 0).sum())
            for i, weights in zip(test, model.predict_proba(features)):
                row = rows[i]
                first, second = sorted(range(len(weights)), key=weights.__getitem__, reverse=True)[:2]
                row.predicted = str(model.classes_[first])
                row.margin = float(weights[first] - weights[second])
                scored.append(row)
    if unseen:
        notes.append(f"{unseen} test messages had no known words. Their predictions used the model intercept alone.")
    return scored, {"method": method, "model": "JJM TF-IDF + logistic regression", "sklearn": sklearn.__version__,
                    "settings": SETTINGS, "training_rows": [len(fit) for fit, _ in splits],
                    "unique_rows": len(rows), "groups": len(set(groups))}


def analyze(args):
    rows, notes, columns = _read(args)
    if args.model:
        from jjm.compare import comparison
        return comparison(args, rows, columns)
    if args.prediction:
        scored, details = rows, {"method": "Saved predictions", "model": "Imported scores"}
        notes.append("All supplied predictions count, including duplicates. Verify that their inputs were held out.")
    else:
        scored, details = _fit(rows, notes)
    ranked = sorted(scored, key=lambda r: (r.margin, r.line))
    curve = review_curve([(r.margin, r.actual != r.predicted) for r in ranked], range(101))
    labels = sorted({r.actual for r in ranked} | {r.predicted for r in ranked})
    lookup = {label: i for i, label in enumerate(labels)}
    return {"engine": ENGINE_VERSION, "title": args.title, "budget": args.review_percent, "sourceRows": len(rows),
            "columns": columns, "notes": notes, "labels": labels, "details": details,
            "includesText": args.include_text, "curve": [
                {k: v for k, v in p.items() if k != "candidate_min_margin"} for p in curve
            ],
            "rows": [[r.line, lookup[r.actual], lookup[r.predicted], r.margin] +
                     ([r.text] if args.include_text else []) for r in ranked]}


def render(data):
    # Keep untrusted values in a non-executable JSON block. JS uses textContent for all CSV values.
    payload = json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    root = files("jjm")
    shell = root.joinpath("report-shell.html").read_text(encoding="utf-8")
    paired = "models" in data
    css = root.joinpath("compare.css").read_text(encoding="utf-8") if paired else ""
    body = root.joinpath("compare.html" if paired else "report.html").read_text(encoding="utf-8")
    return shell.replace("__PAGE_CSS__", css) + body.replace("__REPORT_DATA__", payload)


def write_report(args):
    src = Path(args.csv)
    output = Path(args.output) if args.output else src.with_suffix(".jjm.html")
    if output.suffix.lower() != ".html":
        raise invalid("Choose a new output file ending in .html.")
    if args.output and output.exists():
        raise invalid("That output already exists. Choose a new path with --output.")
    data = analyze(args)
    html = render(data)
    path = output
    number = 1
    while True:
        try:
            with path.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(html)
            break
        except FileExistsError:
            if args.output:
                raise invalid("That output already exists. Choose a new path with --output.") from None
            number += 1
            path = output.with_name(f"{output.stem}-{number}.html")
        except OSError as exc:
            raise errors.ExecutionError(errors.INTERNAL_ERROR, f"Could not save HTML. {exc.strerror}.") from None
    if "models" in data:
        from jjm.compare import summary
        return {"report": str(path.resolve()), **summary(data)}
    point = data["curve"][data["budget"]]
    return {"report": str(path.resolve()), "includes_text": data["includesText"],
            "source_rows": data["sourceRows"], "scored": len(data["rows"]),
            "method": data["details"]["method"], "errors": data["curve"][0]["remaining_errors"],
            "warnings": data["notes"], **point}
