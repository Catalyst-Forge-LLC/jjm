"""Fit a fresh CPU title classifier on the earlier pool and audit its ordered logs."""
from __future__ import annotations

import json
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from jjm.compile import RENDERING_DIGEST, compile_criterion
from jjm.heads.fit import HOLDOUT_FRACTION, MIN_PER_OUTCOME
from jjm.profiles import load_profiles
from trials import verify_grid, verify_local
from trials.verify_audit import check_row
from trials.verify_data import CRITERION, OPTIONS, fingerprint
from trials.wiki_data import PLAN

GROUPS = ("discovery", "validation", "test")


def run(train, groups, raw, digest):
    import sklearn

    if tuple(groups) != GROUPS:
        raise ValueError("Expected discovery, validation and test in that order")
    with TemporaryDirectory() as folder:
        profile = Path(folder) / "title.json"
        profile.write_text(json.dumps({"profiles": [dict(PLAN["small"], id="title", artifacts="heads")]}))
        profiles = load_profiles(str(profile))
        q = verify_grid.template()
        compiled = compile_criterion(CRITERION)
        tick = perf_counter_ns()
        texts, labels = zip(*verify_local.inputs(train, raw, False), strict=True)
        fit = profiles["title"].adapter().fit(compiled, list(texts), list(labels),
                                              label_source={"kind": "provider"}, promote=True)
        fit_ns = perf_counter_ns() - tick
        tick = perf_counter_ns()
        verify_grid.call(profiles, "title", q, train[0][:3])
        warm_ns = perf_counter_ns() - tick
        rows = {name: [verify_grid.call(profiles, "title", q, r[:3]) for r in items]
                for name, items in groups.items()}
        return dict(manifest=digest, rendering=RENDERING_DIGEST, python=platform.python_version(),
                    sklearn=sklearn.__version__, fit_ns=fit_ns, available=len(texts),
                    fitted=fit.artifact["training"]["fit_count"], warm_ns=warm_ns, groups=rows)


def audit(data, manifest):
    fields = {"manifest", "rendering", "python", "sklearn", "fit_ns", "available", "fitted", "warm_ns", "groups"}
    if (type(data) is not dict or data.keys() != fields or data["manifest"] != fingerprint(manifest)
            or data["rendering"] != RENDERING_DIGEST or type(data["groups"]) is not dict
            or data["groups"].keys() != set(GROUPS)
            or any(type(data[k]) is not str or not data[k].strip() for k in ("python", "sklearn"))
            or any(type(data[k]) is not int or data[k] <= 0 for k in ("fit_ns", "warm_ns", "available", "fitted"))):
        raise ValueError("Invalid title log identity, groups or timing")
    counts = manifest["counts"]["train"]
    if (counts.keys() != OPTIONS.keys() or any(type(n) is not int or n < MIN_PER_OUTCOME for n in counts.values())
            or sum(counts.values()) != manifest["train_n"] or data["available"] != manifest["train_n"]):
        raise ValueError("Invalid training population")
    # JJM's stratified holdout rounds within each outcome before summing.
    held = sum(min(n - MIN_PER_OUTCOME, max(1, round(n * HOLDOUT_FRACTION))) for n in counts.values())
    if data["fitted"] != data["available"] - held:
        raise ValueError("Invalid title fit count")
    index, seen = {}, set()
    for name in GROUPS:
        rows = data["groups"][name]
        if type(rows) is not list or len(rows) != len(manifest[name]):
            raise ValueError(f"Incomplete {name} records")
        index[name] = {}
        for item, row in zip(manifest[name], rows, strict=True):
            uid = item[0]
            if type(uid) is not int or uid <= 0 or uid in seen:
                raise ValueError("Invalid or repeated source ID")
            seen.add(uid)
            index[name][uid] = check_row(row, uid, 0)
    return index

if __name__ == "__main__":
    import argparse

    from trials.rules_data import split
    from trials.rules_jev import FROZEN

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    manifest, train, batches, raw = split(args.archive)
    if fingerprint(manifest) != FROZEN:
        raise ValueError("Unrecognized sample")
    with args.out.open("x", encoding="utf8", newline="\n") as stream:
        data = run(train, batches, raw, FROZEN)
        audit(data, manifest)
        json.dump(data, stream, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    print("Available", data["available"], "fitted", data["fitted"])
