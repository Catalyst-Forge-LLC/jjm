from pathlib import Path

import pytest

from trials import rules_scores as s
from trials.rules_draft import read


def test_archive_free_rule_replay_and_generated_site(tmp_path, monkeypatch):
    monkeypatch.setattr("trials.verify_uncertainty.DRAWS", 15)
    report, inputs, table = s.study(read(s.MANIFEST), s.materials())
    saved = read(s.MANIFEST.with_name("rules-report.json"))
    for summary in (report, saved):
        for model in summary["models"].values():
            for path in model["paths"].values():
                for row in path.get("paired", {}).values():
                    row.pop("interval")
    assert report == saved
    assert report["advance"] is False
    primary = report["models"]["jev"]["paths"]
    assert primary["base"]["batch"] == primary["screen"]["batch"]
    assert (primary["all"]["fixes"], primary["all"]["losses"]) == (2, 13)
    assert primary["screen"]["first"]["approval_s"] == 480
    secondary = report["models"]["cpu"]["paths"]["balance"]
    assert secondary["enabled"] == ["R02", "R06", "R07", "R08"]
    assert (secondary["fixes"], secondary["losses"], secondary["new_outside"]) == (30, 3, 2)
    assert secondary["first"]["serial_saved_s"] == pytest.approx(3247.3, abs=.1)
    static = Path(__file__).parents[1] / "site/static"
    assert (static / "benchmarks/rules-decisions.csv").read_text(encoding="utf8") == table
    calculator = s.write_calculator(tmp_path / "costs.html", inputs)
    assert (static / "rules-costs.html").read_text(encoding="utf8") == calculator.read_text(encoding="utf8")
