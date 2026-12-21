"""Invented histories for the local request viewer. No archive or predictions required."""
import pytest

from trials.feedback_features import word_digest
from trials.feedback_stream import WIDTH
from trials.recall_cases import write_cases

A, B, C = "business", "technology", "health"
RULE = [A, B, "word", word_digest("widget"), False]
NOW = WIDTH * 3 + 1


@pytest.fixture
def histories():
    stream = [(i, f"Widget {i} </summary><script>oops()</script>", C, f"hidden-{i}", i * 1000)
              for i in range(1, NOW+3)]
    stream[NOW-1] = (NOW, "Widget & Co", A, "story-name", NOW*1000)
    wait = dict(uid=NOW, block=4, drafted=2, lag=2, rule=RULE.copy(), fixes=[WIDTH+1, 2],
                losses=[WIDTH*2+1], triggers=4, original=A, answer=B, after=B, queued=False,
                accepted=True, retired=6, impact=[4, 2, 1])
    case = dict(wait, accepted=None, impact=None, retired=None, answer=A, after=B)
    decline = dict(wait, accepted=False, impact=None, retired=None, answer=A, after=A)
    june = dict(wait=[wait], case=[case], selective=[decline])
    repeat = dict(wait=[], case=[], selective=[])
    return {"june": stream, "repeat": []}, {"june": june, "repeat": repeat}


def _section(html, key):
    return html.split(f'<section id="{key}">')[1].split("</section>")[0]


def test_request_uses_only_prior_snapshot_and_hides_outcomes(tmp_path, histories):
    out = tmp_path / "local.html"
    assert write_cases(out, *histories) == out
    html = out.read_text(encoding="utf8")
    assert "default-src 'none'" in html and "<script" not in html and 'src="' not in html
    assert "Widget &amp; Co" in html and "Widget 2 &lt;/summary&gt;" in html
    assert "hidden-" not in html and "story-name" not in html and RULE[3] not in html
    assert "Local inspection only" in html and "CC BY 4.0" in html
    assert html.count("<section ") == 6 and html.count('href="#repeat-') == 3
    assert "No requests" in _section(html, "repeat-case")
    wait = _section(html, "june-wait")
    evidence, outcome = wait.split("<details><summary>Reveal simulated outcome")
    assert "Block 4 · 1970-01-01 00:02:31 UTC" in evidence
    assert "Drafted after block 2" in evidence and "Waited 2 blocks" in evidence
    assert "the title contains “widget”" in evidence and "Earlier matches 4" in evidence
    assert evidence.index("Widget 2 ") < evidence.index("Widget 51 ") < evidence.index("Widget 101 ")
    assert "Widget 3 " not in html and "Widget 152 " not in html
    assert "Health" not in html and "Archive" not in evidence and "Unreviewed harm" not in evidence
    assert "Unreviewed harm" in outcome and "Unreviewed miss" in outcome and "Archive Business" in outcome
    assert "Retired after block 6" in outcome and "Decision and withdrawal time 90 s" in wait
    assert "Changed decisions 4 · Fixes 2 · Harms 1 · Other misses 1" in outcome
    with pytest.raises(FileExistsError):
        write_cases(out, *histories)


def test_case_inspection_decline_and_multiple_rule_requests(tmp_path, histories):
    sources, examples = histories
    wait = examples["june"]["wait"]
    wait.append(dict(wait[0], rule=[A, B, "runner", "", False], retired=None))
    html = write_cases(tmp_path / "cases.html", sources, examples).read_text(encoding="utf8")
    case = _section(html, "june-case")
    assert "Extra inspection time 15 s" in case and "No rule activated" in case
    assert "Spoiled a match" in case
    assert "Miss after check" in case and "Unreviewed harm" not in case and "Rule lifetime" not in case
    selective = _section(html, "june-selective")
    assert "Rule declined" in selective and "Decision and withdrawal time 60 s" in selective
    assert "Rule lifetime" not in selective
    wait = _section(html, "june-wait")
    assert wait.count("Widget &amp; Co") == 2 and "Requests 2" in wait and "Active at the end" in wait


@pytest.mark.parametrize("already_queued", [False, True])
def test_case_matches_use_the_existing_queue_once(tmp_path, histories, already_queued):
    cases = histories[1]["june"]["case"]
    cases[0]["queued"] = already_queued
    cases.append(dict(cases[0], uid=NOW+1, queued=True, after=C))
    html = write_cases(tmp_path / "queued.html", *histories).read_text(encoding="utf8")
    case = _section(html, "june-case")
    assert "Ordinary check, already queued · Corrected a miss" in case
    assert case.count("No rule activated") == 2 and "Unreviewed" not in case
    if already_queued:
        assert "Matches 2 · Already queued 2 · Additional checks 0 · Extra inspection time 0 s" in case
    else:
        assert "Additional check · Spoiled a match" in case
        assert "Matches 2 · Already queued 1 · Additional checks 1 · Extra inspection time 15 s" in case


def test_reject_duplicate_case_checks(tmp_path, histories):
    cases = histories[1]["june"]["case"]
    cases.append(dict(cases[0], rule=[A, B, "runner", "", False]))
    with pytest.raises(ValueError, match="one case check"):
        write_cases(tmp_path / "duplicate.html", *histories)


@pytest.mark.parametrize("change", [
    dict(uid=999), dict(block=3), dict(lag=1), dict(fixes=[NOW+1]), dict(uid=NOW+1, losses=[NOW]),
    dict(fixes=[2, 2]), dict(losses=[2]), dict(retired=1), dict(impact=[1, 1, 1]),
    dict(rule=[A, B, "word", word_digest("unseen"), False]),
])
def test_reject_unavailable_evidence_and_inconsistent_requests(tmp_path, histories, change):
    histories[1]["june"]["wait"][0].update(change)
    out = tmp_path / "bad.html"
    with pytest.raises(ValueError):
        write_cases(out, *histories)
    assert not out.exists()
