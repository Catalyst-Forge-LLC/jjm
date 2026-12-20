"""Keep the source-free decision download and headline comparisons tied to every recorded pass."""
import json
from pathlib import Path

from trials.wiki_data import MANIFEST
from trials.wiki_scores import RESULTS, analyze, comparison_csv


def test_wikinews_report_and_download_match_the_recorded_runs():
    manifest = json.loads(MANIFEST.read_bytes())
    data = json.loads(RESULTS.read_bytes())
    metrics = analyze(data, manifest)
    csv = Path("site/static/benchmarks/wikinews-decisions.csv")
    assert comparison_csv(data, manifest) == csv.read_text(encoding="utf8")
    page = Path("site/pages/news.md").read_text(encoding="utf8")
    report = Path("docs/WIKINEWS.md").read_text(encoding="utf8")
    assert f"(/benchmarks/{csv.name})" in page
    for method, result in metrics["methods"].items():
        assert result["varied"] == dict(choice=int(method == "H"), calls=0, score=0)
        assert all(n == 240 for n in result["covered"])
        if method in "SHR":
            digits = 2 if method == "S" else 1
            assert f"| {result['median_s']:.{digits}f} s | {result['correct'][0]} | {result['calls'][0]} |" in page
        for seconds in result["seconds"]:
            assert f"{seconds:.3f}" in report
    first = metrics["rounds"][0]
    assert first["R_vs"]["H"] == dict(fixes=3, regressions=4, changed=8)
    assert first["groups"]["technology"]["correct"]["R"] == 55
    assert first["groups"]["technology"]["correct"]["H"] == 56
    assert first["groups"]["non_technology"]["correct"]["H"] == first["groups"]["non_technology"]["correct"]["R"] == 161
    assert 21302 in first["differing_ids"]["R_vs_H_regressions"]
    assert 20294 in first["differing_ids"]["R_vs_H_fixes"]
    assert metrics["primary"]["paired_95_pp"] == [-2.5, 100 * 4 / 240]
    for rnd in metrics["rounds"]:
        assert not rnd["differing_ids"]["R_vs_S_scores"]
        assert not rnd["differing_ids"]["kept_R_vs_S"]
        assert not rnd["differing_ids"]["referred_R_vs_H"]
    assert metrics["methods"]["H"]["correct"] == [217, 216, 216]
    assert metrics["methods"]["R"]["correct"] == [216] * 3
    assert not metrics["rounds"][1]["differing_ids"]["J_vs_H"]
