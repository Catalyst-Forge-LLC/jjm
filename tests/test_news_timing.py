"""News trial invariants using invented rows and committed timings. No inference required."""
import json
from pathlib import Path

import pytest

from trials.news_scores import RESULTS, analyze, comparison_csv
from trials.news_timing import CUT, split


def test_earlier_stories_only_and_one_later_title_per_story():
    rows = [(i, f"Ticket {i}", "business", "a", CUT - 1) for i in range(6)]
    rows += [
        (6, "Earlier one", "health", "cross", CUT - 1),
        (7, "Later one", "health", "cross", CUT),
        (8, " TICKET   1 ", "business", "b", CUT),
        (9, "New title", "business", "b", CUT + 1),
        (10, "Same story", "business", "b", CUT + 2),
        (11, "Another story", "technology", "c", CUT + 3),
    ]
    train, test, available, crossing = split(rows, size=2)
    assert [row[0] for row in train] == [0, 1, 2, 3]
    assert {row[0] for row in test} == {9, 11}
    assert available == 2 and crossing == 1
    with pytest.raises(ValueError):
        split(rows, size=3)


def test_timing_audit_rejects_missing_rows_and_impossible_calls():
    data = json.loads(RESULTS.read_bytes())
    first = data["runs"][0]["decisions"]
    first[0][1] = 1
    with pytest.raises(ValueError, match="call count"):
        analyze(data)
    first.pop()
    with pytest.raises(ValueError, match="Incomplete"):
        analyze(data)


def test_timing_results_csv_and_site_match_all_nine_passes():
    data = json.loads(RESULTS.read_bytes())
    metrics = analyze(data)
    home = Path("site/pages/about.md").read_text(encoding="utf8").split('class="proof-panel proof-news"')[1]
    card = home.split('class="proof-panel proof-service"')[0]
    page = Path("site/pages/news.md").read_text(encoding="utf8")
    assert f"{metrics['saved_percent']:.0f}% less time" in card
    assert f"{metrics['saved_s']:.0f} seconds" in card
    assert f"{metrics['fit_s']:.2f} seconds" in page
    for key, count, calls in [("S", 202, 0), ("D", 206, 240), ("R", 216, 89)]:
        method = metrics["methods"][key]
        assert method["varied"] == 0
        assert method["correct"] == [count] * 3
        assert method["calls"] == [calls] * 3
        assert f">{count}</span>" in card
        precision = 2 if key == "S" else 1
        assert f">{method['median_s']:.{precision}f}s</span>" in card
        for duration in method["seconds"]:
            assert f"{duration:.3f}" in page
    assert metrics["changes"] == [dict(wins_vs_direct=13, losses_vs_direct=3,
                                       fixes_vs_small=18, regressions_vs_small=4)] * 3
    csv_file = Path("site/static/benchmarks/news-decisions.csv")
    assert csv_file.read_text(encoding="utf8") == comparison_csv(data)
    assert "headline" not in csv_file.read_text(encoding="utf8")


def test_export_refuses_to_hide_variation():
    data = json.loads(RESULTS.read_bytes())
    answer = data["runs"][1]["decisions"][0]
    answer[0] = "business" if answer[0] != "business" else "health"
    assert analyze(data)["methods"]["D"]["varied"] == 1
    with pytest.raises(ValueError, match="changing decisions"):
        comparison_csv(data)
