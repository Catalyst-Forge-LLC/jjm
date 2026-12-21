from datetime import date
from types import SimpleNamespace

import pytest

from trials.evidence_viewer import card, write_viewer


def example(opened=True):
    article = 123, date(2014, 1, 1), 'Headline <script>alert("x")</script>', "health"
    candidates = [(2, "First line"), (5, 'Second line </script><button>Go</button>')]
    def result(choice, line):
        return SimpleNamespace(choice=choice, line=line, calls=1, first="business", second="health",
                               primary=.6 if opened else .8, gaps=[.02, .4])

    results = dict(T=result("business", 0), L=result("business", 2), P=result("health", 5),
                   A=result("health", 5) if opened else result("business", 0), R=result("health", 5))
    return article, candidates, results


def test_explain_decision_without_executing_source_text(tmp_path):
    flags, html = card(*example(), rank=2)
    assert flags["gain"] == flags["different"] == 1 and not flags["wrong"]
    assert "Line 5 · Difference 0.4000 · Selected" in html
    assert "<script>" not in html and "<button>" not in html and "&lt;button&gt;" in html
    target = tmp_path / "inspection.html"
    write_viewer(target, [(flags, html)])
    page = target.read_text(encoding="utf8")
    assert "default-src 'none'" in page and "Gained a match (1)" in page
    assert "CC BY 2.5" in page and 'src="http' not in page
    with pytest.raises(FileExistsError):
        write_viewer(target, [])


def test_separate_closed_story_from_actual_read():
    flags, html = card(*example(opened=False), rank=17)
    assert flags["escaped"] and flags["skipped"] and not flags["different"]
    assert "Would select" in html
    article, candidates, results = example()
    with pytest.raises(ValueError):
        card(article, candidates[::-1], results, 15)
    results["A"].line = 2
    with pytest.raises(ValueError):
        card(article, candidates, results, 15)
