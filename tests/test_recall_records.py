import csv
import json
import shutil
import subprocess
import sys

import pytest

from trials import recall_scores as scores

ROOT = scores.stream.run.HERE
STATIC = ROOT.parent/"site"/"static"


def test_saved_recall_exports_and_timeline_totals(tmp_path, monkeypatch):
    report, page, table = (tmp_path/f for f in ("scores.json", "compare.html", "blocks.csv"))
    monkeypatch.setattr(sys, "argv", ["recall_scores", "--report", str(report), "--viewer", str(page),
                                      "--csv", str(table)])
    scores.main()
    data = scores.read(report)
    assert data == scores.read(ROOT/"recall-report.json")
    html = page.read_text(encoding="utf8")
    assert html == (STATIC/"recall-costs.html").read_text(encoding="utf8")
    assert table.read_text(encoding="utf8") == (STATIC/"benchmarks/recall-blocks.csv").read_text(encoding="utf8")
    payload = json.loads(html.split('id="evidence">')[1].split("</script>")[0])
    with table.open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 322
    for window, (n, checks) in {"june": (1125, 112), "repeat": (1143, 114)}.items():
        packet = data["windows"][window]
        means = packet["means"]
        assert means["base"]["reviews"] == checks and means["base"]["n"] == n
        assert packet["timing_test"]
        for k in ("correct", "after", "edits", "losses", "retired"):
            assert means["immediate"][k] == means["wait"][k]
        for mode, mean in means.items():
            current = [r for r in rows if r["window"] == window and r["strategy"] == mode]
            blocks = payload[window]["paths"][mode]["blocks"]
            for k in ("reviews", "cards", "extra", "retired", "proposals", "correct", "after",
                      "human_s", "machine_s", "serial_s"):
                assert sum(float(b[k]) for b in current) == pytest.approx(mean[k], abs=1e-6)
                if k in blocks[0]:
                    assert sum(b[k] for b in blocks) == pytest.approx(mean[k], abs=1e-6)
            assert mean["serial_s"] == pytest.approx(mean["machine_s"] + 15*mean["reviews"]
                + 30*(mean["edits"]+mean["retired"]) + 180*mean["residual"] + 60*mean["proposals"])
        assert means["case"]["cards"] >= means["case"]["extra"] == means["gap"]["extra"] == means["random"]["extra"]

@pytest.mark.skipif(not shutil.which("node"), reason="Node needed for display checks")
def test_visible_times_across_real_block_means():
    page = (STATIC/"recall-costs.html").read_text(encoding="utf8")
    paths = json.loads(page.split('id="evidence">')[1].split("</script>")[0])
    report = scores.read(ROOT/"recall-report.json")["windows"]
    script = page.split("<script>")[1].split("</script>")[0] + """
const {paths, report} = JSON.parse(require("fs").readFileSync(0, "utf8"));
const assert = require("node:assert/strict");
const rates = {reviews:15, edits:30, residual:180, proposals:60, retired:30, asks:0, reading:0};
for (const [period, stream] of Object.entries(paths)) {
  for (const [key, path] of Object.entries(stream.paths)) {
    const totals = cumulative(path.blocks, rates, key).at(-1);
    const expected = report[period].means[key];
    assert.equal(fmt(totals.human), fmt(expected.human_s / 60));
    assert.equal(fmt(totals.serial), fmt(expected.serial_s / 60));
    assert.equal(fmt(totals.post), fmt(100 * expected.post));
  }
}
"""
    result = subprocess.run([shutil.which("node"), "-e", script], text=True, encoding="utf8",
                            input=json.dumps(dict(paths=paths, report=report)), capture_output=True, timeout=15)
    assert result.returncode == 0, result.stderr
