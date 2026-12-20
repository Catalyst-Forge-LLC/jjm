"""Exploratory policy replay. The older 240 have known title outcomes. No speed claims."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from jjm.compile import compile_criterion, render_state
from jjm.profiles import load_profiles
from trials import desk_data, desk_scores, wiki_data, wiki_scores
from trials.desk_data import content, fingerprint, lead
from trials.desk_run import decide
from trials.news_timing import BELOW, CRITERION, ROOT, OPTIONS
from trials.paired import DIGEST, TAG
from trials.wiki_timing import guard, request

RESULTS = Path(__file__).with_name("gate-results.json")


def replay(labels, title, richer, jev):
    """Inputs contain (answer, top weight) for the two small models and JEV choices."""
    ids = set(labels)
    if not ids or any(set(v) != ids for v in (title, richer, jev)):
        raise ValueError("Expected complete aligned predictions")
    candidates = {i for i in ids if richer[i][1] >= BELOW}
    both = {i for i in candidates if title[i][1] >= BELOW and title[i][0] == richer[i][0]}
    same_count = set(sorted(ids, key=lambda i: (-richer[i][1], i))[:len(both)])

    def score(keep):
        answers = {i: richer[i][0] if i in keep else jev[i] for i in ids}
        return dict(correct=sum(answers[i] == labels[i] for i in ids), calls=len(ids)-len(keep),
                    wrong_kept=sum(answers[i] != labels[i] for i in keep),
                    different_from_jev=sorted(i for i in keep if answers[i] != jev[i]),
                    fixes=sorted(i for i in keep if answers[i] == labels[i] != jev[i]),
                    losses=sorted(i for i in keep if answers[i] != labels[i] == jev[i]))
    return dict(all_jev=score(set()), context=score(candidates), both=score(both),
                matched_count=score(same_count), swapped_per_side=len(both-same_count),
                only_both=sorted(both-same_count), only_matched=sorted(same_count-both))


def inputs(archive):
    _, train, _, leads = desk_data.scenario(archive)
    raw = wiki_data.records(archive)
    prior = json.loads(wiki_data.MANIFEST.read_bytes())
    _, later, _ = wiki_data.partition(raw)
    test = later[:wiki_data.SIZE]
    if list(map(wiki_data.identity, test)) != prior["test"]:
        raise ValueError("Previous cohort changed")
    leads.update({i: lead(raw[i-1]["text"]) for i, *_ in test})
    return train, test, leads


def collect(archive, host, stream):
    train, test, leads = inputs(archive)
    template = json.loads((ROOT / "examples/routing/request.json").read_bytes())
    template.update(criteria=[CRITERION], scope_id="trial.gate", timeout_ms=wiki_data.PLAN["timeout_ms"])

    def prepare(row):
        i, day, title, label = row
        return request(template, (i, day, content(title, leads[i]), label))

    with TemporaryDirectory() as tmp:
        profile = Path(tmp)/"p.json"
        large = dict(id="jev", adapter="autotrust-jev", model=TAG, digest=DIGEST, endpoint=host)
        profile.write_text(json.dumps(dict(profiles=[dict(wiki_data.PLAN["small"], artifacts="heads"), large])))
        profiles = load_profiles(str(profile))
        small, server = profiles["cpu"].adapter(), profiles["jev"].adapter()
        version = guard(server)
        texts = [render_state({"content": content(t, leads[i]), "evidence": []}) for i, _, t, _ in train]
        fit = small.fit(compile_criterion(CRITERION), texts, [r[3] for r in train],
                        label_source={"kind": "provider"}, promote=True)
        result = dict(desk=fingerprint(json.loads(desk_data.MANIFEST.read_bytes())),
                      prior=desk_data.PLAN["prior"], version=version, model=DIGEST,
                      fitted=fit.artifact["training"]["fit_count"], rows=[])
        decide("E", prepare(train[0]), profiles)
        for i, row in enumerate(test):
            req = prepare(row)
            cpu = decide("C", req, profiles)
            rich = decide("E", req, profiles)
            result["rows"].append([row[0], fingerprint(leads[row[0]]) if leads[row[0]] else None,
                                   cpu[0], cpu[3], rich[0]])
            if (i+1) % 60 == 0:
                if guard(server) != version:
                    raise RuntimeError("Server changed")
                print(i+1, "records", flush=True)
        json.dump(result, stream, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def compare(data):
    desk = json.loads(desk_data.MANIFEST.read_bytes())
    prior = json.loads(wiki_data.MANIFEST.read_bytes())
    labels, old = wiki_scores.audit(json.loads(wiki_scores.RESULTS.read_bytes()), prior)
    measured = json.loads(desk_data.RESULTS.read_bytes())
    current, rounds = desk_scores.audit(measured, desk)
    if (data["version"] != measured["ollama"] or type(data["fitted"]) is not int
            or data["fitted"] != measured["fits"]["context"]["fitted"]):
        raise ValueError("Server version or fitted count differs from the desk trial")
    if (data["desk"] != fingerprint(desk) or data["prior"] != fingerprint(prior)
            or data["prior"] != desk_data.PLAN["prior"] or data["model"] != DIGEST
            or len(data["rows"]) != len(labels)):
        raise ValueError("Invalid model or cohort")
    richer, jev = {}, {}
    for i, (uid, sha, answer, score, large) in zip(labels, data["rows"], strict=True):
        if (type(uid) is not int or i != uid or answer not in OPTIONS or large not in OPTIONS or not desk_scores.weight(score)
                or (sha is not None and (not isinstance(sha, str) or not re.fullmatch("[a-f0-9]{64}", sha)))):
            raise ValueError("Invalid record or score")
        richer[i], jev[i] = (answer, score), large
    original = {i: (p.choice, p.score) for i, p in old[0]["S"].items()}
    first = rounds[0]
    return dict(development=replay(current, {i: (p.choice, p.top) for i, p in first["S"].items()},
                                   {i: (p.choice, p.top) for i, p in first["C"].items()},
                                   {i: p.choice for i, p in first["E"].items()}),
                regression=replay(labels, original, richer, jev))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--ollama")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.ollama or args.out:
        if not (args.ollama and args.out and args.archive):
            parser.error("Live comparison needs an archive, private endpoint and new output path")
        with args.out.open("x", encoding="utf8", newline="\n") as stream:
            collect(args.archive, args.ollama, stream)
    else:
        data = json.loads(RESULTS.read_bytes())
        if args.archive:
            _, test, leads = inputs(args.archive)
            if [(r[0], fingerprint(leads[r[0]]) if leads[r[0]] else None) for r in test] != [
                    (r[0], r[1]) for r in data["rows"]]:
                raise ValueError("Excerpt version changed")
        print(json.dumps(compare(data), indent=2))
