"""Generate the CPU review-budget curve from the pinned eight-team Banking77 split.

Run python -m trials.routing.review in an environment with the text extra.
No network requests, untracked input paths, ticket texts or IDs in the report.
"""
from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path

from jjm.adapters.tfidf_adapter import TfidfAdapter
from jjm.heads.artifact import ArtifactStore
from jjm.profiles import Profile
from jjm.replay import replay
from trials.routing import data
from trials.routing.tfidf_backend import BENCH, ROOT, SETTINGS


def measure():
    split = json.loads((BENCH / "results/gpu-full-20261015/split.json").read_text())

    def subset(name):
        rows = data.load("train" if name == "validation" else name)
        return [rows[int(key.split(":")[1])] for key in split[name]]

    train, test = subset("train"), subset("test")
    validation = subset("validation")
    if (set(split["train"]) & set(split["validation"]) or
            set(data.texts(train + validation)).intersection(data.texts(test))):
        raise ValueError("Exact train/test overlap")
    with tempfile.TemporaryDirectory() as tmp:
        store = ArtifactStore(Path(tmp) / "heads")
        adapter = TfidfAdapter(store, SETTINGS)
        adapter.fit(data.compiled(), data.texts(train), [r["team"] for r in train],
                    label_source={"kind": "human"}, promote=True)
        profiles = {"text": Profile("text", "review-1", "real", "tfidf", {}, lambda: TfidfAdapter(store, SETTINGS))}
        template = json.loads((ROOT / "examples/tfidf/request.json").read_text())
        template.update(profile_id="text", scope_id="trial.banking77", criteria=[data.criterion()])

        def lines(rows):
            for row in rows:
                yield json.dumps({"label": row["team"], "state": {
                    "content": {"message": row["text"]}, "observed_at": template["state"]["observed_at"]
                }}).encode()

        # Choose a fixed threshold using only the validation queue before opening the test queue.
        plan = replay(template, lines(validation), profiles, [10])
        threshold = plan["curve"][0]["candidate_min_margin"]
        if threshold is None or plan["gates"]["pass"] != len(validation):
            raise ValueError("No usable validation cut")
        fixed = copy.deepcopy(template)
        fixed["requirements"]["min_margin"] = threshold
        applied = replay(fixed, lines(test), profiles, [0])
        if applied["gates"]["reject"] or applied["gates"]["hold"] != applied["scored_holds"]:
            raise ValueError("Unexpected gate failure")
        report = replay(template, lines(test), profiles, range(101))
        if report["gates"]["pass"] != len(test):
            raise ValueError("Unexpected non-pass in baseline")
        if (report["errors_among_passes"] != applied["errors_among_passes"] + applied["errors_among_scored_holds"]
                or not plan["artifact_id"] == applied["artifact_id"] == report["artifact_id"]):
            raise ValueError("Mismatch across runs")
        return {"train_rows": len(train), "validation": plan, "fixed_threshold_test": applied, **report}


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
