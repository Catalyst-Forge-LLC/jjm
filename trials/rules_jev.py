"""Collect the title decisions used by the editorial rule experiment."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import platform

from trials import verify_grid as grid
from trials.rules_data import GROUPS, fingerprint, split
from trials.verify_audit import check_row

FROZEN = "05f1e2a59bfc4d4f7fc0f9d661e3cb239e57c780009dc932a289344962a56b5a"


def audit(data, manifest):
    if (fingerprint(manifest) != FROZEN or data["manifest"] != FROZEN or "failure" in data
            or data["model"] != grid.DIGEST or data["rendering"] != grid.RENDERING_DIGEST
            or not data["python"] or not data["version"] or type(data["warm_ns"]) is not int
            or data["warm_ns"] <= 0 or list(data["groups"]) != list(GROUPS)):
        raise ValueError("Inconsistent title model, sample or incomplete collection")
    return {name: {r[0]: check_row(row, r[0], 0)
                   for r, row in zip(manifest[name], data["groups"][name], strict=True)}
            for name in GROUPS}


def collect(manifest, train, groups, endpoint, stream):
    if fingerprint(manifest) != FROZEN:
        raise ValueError("Unrecognized sample")
    q = grid.template()
    data = dict(manifest=FROZEN, model=grid.DIGEST, rendering=grid.RENDERING_DIGEST,
                python=platform.python_version(), groups={})

    def save():
        stream.seek(0)
        json.dump(data, stream, allow_nan=False, separators=(",", ":"))
        stream.write("\n")
        stream.truncate()
        stream.flush()

    try:
        with grid.connection(endpoint) as (profiles, server):
            version = data["version"] = grid.guard(server)
            data["warm_ns"] = grid.call(profiles, "jev", q, train[0][:3])[3]
            print("Title warm-up completed", flush=True)
            for name in GROUPS:
                grid.check(server, version)
                rows = data["groups"][name] = []
                for r in groups[name]:
                    rows.append(grid.call(profiles, "jev", q, r[:3]))
                    if len(rows) % 100 == 0 or len(rows) == len(groups[name]):
                        grid.check(server, version)
                        save()
                        print(name, len(rows), round(sum(x[3] for x in rows)/1e9, 2), flush=True)
        audit(data, manifest)
        save()
    except Exception as exc:
        data["failure"] = type(exc).__name__
        save()
        raise


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive", type=Path, required=True)
    cli.add_argument("--ollama", required=True)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    manifest, train, groups, _ = split(args.archive)
    with args.out.open("x", encoding="utf8", newline="\n") as stream:
        collect(manifest, train, groups, args.ollama, stream)
