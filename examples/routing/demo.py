"""Offline first run. Fit a disposable CPU profile and preview referrals without starting JEV."""
from __future__ import annotations

import json
import sys
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from jjm.cli import main

HERE = Path(__file__).resolve().parent


def demo():
    with TemporaryDirectory() as tmp:
        config = json.loads((HERE / "profiles.json").read_bytes())
        config["profiles"][0]["artifacts"] = "heads"
        file = Path(tmp) / "profiles.json"
        file.write_text(json.dumps(config), encoding="utf8")
        args = ["--profiles", str(file)]
        with redirect_stdout(sys.stderr):
            code = main(args + ["fit", "--profile", "cpu", "--criterion", str(HERE / "criterion.json"),
                               "--examples", str(HERE / "train.jsonl"), "--label-source", "synthetic", "--promote"])
        if code:
            return code
        return main(args + ["route", "--request", str(HERE / "request.json"), "--to", "jev",
                           "--below", "0.40", "--preview", "--examples", str(HERE / "test.jsonl"),
                           "--labeled", "--summary"])


if __name__ == "__main__":
    raise SystemExit(demo())
