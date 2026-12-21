"""Check for reused prose across time splits and among held-out stories."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from trials.evidence_overlap import overlap
from trials.verify_data import passages, split


def check(train, calibration, test, raw):
    report = overlap(train + calibration, test, raw, extract=passages)
    middle = {r[0] for r in calibration}
    report["counts"]["earlier"] = report["counts"].pop("train")
    report.pop("test_train_pairs")
    for pair in report["pairs"]:
        if pair["other_row"] in middle:
            pair["other_cohort"] = "calibration"
    for key in ("train", "calibration"):
        report[f"test_{key}_pairs"] = sum(row["other_cohort"] == key for row in report["pairs"])
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    a = cli.parse_args()
    print(json.dumps(check(*split(a.archive)[1:]), indent=2))
