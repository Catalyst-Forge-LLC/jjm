"""Fit the three calibration models, then time unlabeled policy decisions once."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from time import perf_counter_ns

from trials.verify_audit import audit_grid, audit_local
from trials.verify_data import MANIFEST, fingerprint
from trials.verify_grid import FROZEN, GRID, HERE
from trials.verify_local import LOCAL
from trials.verify_policy import METHODS, calibrate, policy

MODELS = HERE / "verify-models.json"


def read(path):
    return json.loads(path.read_bytes())


def load_trials(grid_path, local_path):
    manifest, grid_data, cpu_data = map(read, (MANIFEST, grid_path, local_path))
    grid = audit_grid(grid_data, manifest)
    local = audit_local(cpu_data, manifest)
    extraction = {i: ns for i, ns, _ in cpu_data["test"]}
    return manifest, grid_data, cpu_data, grid, local, extraction


def training(manifest, grid, local):
    labels = {r[0]: r[1] for r in manifest["calibration"]}
    return calibrate(labels, grid["calibration"], local["calibration"])


def signature(path):
    # Decisions and ranks should be portable even if a probability's last bit changes.
    return fingerprint([sorted(path["selected"].items()), sorted(path["opened"]),
                        sorted(path["choices"].items()), path["ranking"], path["calls"]])


def sources(grid_data, cpu_data):
    return dict(manifest=FROZEN, grid=fingerprint(grid_data), local=fingerprint(cpu_data),
                server=grid_data["version"], sklearn=cpu_data["sklearn"])


def freeze(trials):
    import sklearn

    manifest, grid_data, cpu_data, grid, local, extraction = trials
    if cpu_data["sklearn"] != sklearn.__version__:
        raise ValueError("Fit and feature classifier versions differ")
    start = perf_counter_ns()
    models = training(manifest, grid, local)
    elapsed = perf_counter_ns() - start
    paths = {k: policy(k, grid["test"], local["test"], models, extraction) for k in METHODS}
    return dict(sources=sources(grid_data, cpu_data), fit_ns=elapsed, models=models,
                model_digest=fingerprint(models), signatures={k: signature(v) for k, v in paths.items()},
                policy_ns={k: v["time_ns"]["policy"] for k, v in paths.items()})


def validate(saved):
    if saved["sources"]["manifest"] != FROZEN or saved["model_digest"] != fingerprint(saved["models"]):
        raise ValueError("Verification coefficients or sample changed")
    if (saved["policy_ns"].keys() != METHODS.keys() or saved["signatures"].keys() != METHODS.keys()
            or any(type(v) is not int or v <= 0 for v in (saved["fit_ns"], *saved["policy_ns"].values()))):
        raise ValueError("Invalid policy timing record")


def replay(trials, saved):
    validate(saved)
    _, grid_data, cpu_data, grid, local, extraction = trials
    if saved["sources"] != sources(grid_data, cpu_data):
        raise ValueError("Prediction logs differ from fit inputs")
    paths = {}
    for k in METHODS:
        p = policy(k, grid["test"], local["test"], saved["models"], extraction)
        if signature(p) != saved["signatures"][k]:
            raise ValueError(f"{k} decision or queue drifted")
        p["time_ns"]["policy"] = saved["policy_ns"][k]
        paths[k] = p
    return paths


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--grid", type=Path, default=GRID)
    cli.add_argument("--local", type=Path, default=LOCAL)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    data = freeze(load_trials(args.grid, args.local))
    with args.out.open("x", encoding="utf8", newline="\n") as out:
        json.dump(data, out, separators=(",", ":"), allow_nan=False)
        out.write("\n")
    print("Calibration counts", {k: v["counts"] for k, v in data["models"].items()})
