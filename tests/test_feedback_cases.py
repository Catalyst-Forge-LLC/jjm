"""The local case history uses invented headlines and synthetic feedback events."""
from copy import deepcopy

import pytest

from trials.feedback_cases import write_cases
from trials.feedback_features import word_digest
from trials.feedback_learn import POLICIES, Rule, Story
from trials.feedback_stream import MODELS, WIDTH, simulate

A, B, C = "business", "technology", "health"
WORD = [A, B, "word", word_digest("widget"), False]
OTHER = [A, B, "runner", "", False]


@pytest.fixture
def sample():
    def trace(guarded):
        # An unreviewed miss returns at block 3. A second correction arrived at block 2.
        journal = [
            [81, 1, A, A, False, A, B, [], False],
            [12, 2, A, A, True, B, B, [], False],
            [87, 3, C, C, False, C, C, [], False],
            [14, 4, A, B, False, B, B, [WORD], False],
            [15, 4, A, B, False, B, C, [WORD], False],
            [16, 4, A, B, True, A, A, [WORD], False],
            [17, 5, A, A if guarded else B, False, A if guarded else B, B, [] if guarded else [WORD], False],
        ]
        events = [dict(action="promote", rule=WORD, block=3, fixes=[12, 81], losses=0, triggers=2)]
        if guarded:
            events.append(dict(action="retire", block=4, rule=WORD, uid=16, channel="review"))
        return dict(journal=journal, events=events, blocks=[{"n": n} for n in (1, 1, 1, 3, 1)])

    data = {model: {p: trace(p == "guarded") for p in POLICIES} for model in MODELS}
    stream = [(uid, f"Widget {uid} </summary><script>oops()</script>", tag, f"story-{uid}", i * 1000)
              for i, (uid, _, _, _, _, _, tag, *_) in enumerate(data["cpu"]["guarded"]["journal"])]
    return stream, data


def _section(html, key="cpu-guarded"):
    return html.split(f'<section id="{key}">')[1].split("</section>")[0]


def test_distinguish_visible_support_subsequent_effects_and_retirement(tmp_path, sample):
    out = tmp_path / "local.html"
    assert write_cases(out, *sample) == out
    html = out.read_text(encoding="utf8")
    assert "seed 0" in html and "Local inspection only" in html and "CC BY 4.0" in html
    assert "default-src 'none'" in html and "<script" not in html and 'src="' not in html
    assert html.count("<section ") == 6 and '-limited"' not in html
    assert "Widget 87" not in html and "Widget 12 &lt;/summary&gt;" in html and "story-12" not in html
    guarded = _section(html)
    assert "the title contains “widget”" in guarded and WORD[3] not in html
    assert guarded.index("Review after block 2") < guarded.index("Repair after block 3")
    assert "Supporting edits 2" in guarded and "Outcomes from block 4" in guarded
    assert "Later changes 3 · Fixes 1 · Losses 1 · Other misses 1" in guarded
    assert "Changed one miss to another" in guarded and "Retired after block 4" in guarded
    assert "Widget 17" not in guarded
    eager = _section(html, "cpu-eager")
    assert "Widget 17" in eager and "Active at the end" in eager and "Distinct changes 4" in eager
    with pytest.raises(FileExistsError):
        write_cases(out, *sample)


def test_wrong_review_can_support_a_promotion_before_a_later_repair(tmp_path, sample):
    stream, traces = sample
    stream[1] = (12, "Widget headline", A, "second", 1000)
    for paths in traces.values():
        for t in paths.values():
            t["journal"][1][6] = A
    html = write_cases(tmp_path / "bad-vote.html", stream, traces).read_text(encoding="utf8")
    assert "supporting edit disagreed with the archive on #12" in html
    assert "Review after block 2 · Business → Science and technology" in html


def test_overlap_and_no_proposals(tmp_path, sample):
    stream, traces = sample
    eager = traces["cpu"]["eager"]
    eager["events"].insert(0, dict(action="promote", rule=OTHER, block=2, fixes=[12], losses=0, triggers=1))
    eager["journal"][3][7].append(OTHER)
    empty = deepcopy(eager)
    empty["events"] = []
    for r in empty["journal"]:
        r[3] = r[5] = r[2]
        r[7] = []
    traces["jev"]["guarded"] = empty
    html = write_cases(tmp_path / "overlap.html", stream, traces).read_text(encoding="utf8")
    assert "No rules promoted" in _section(html, "jev-guarded")
    chapter = _section(html, "cpu-eager")
    assert "Distinct changes 4" in chapter and chapter.count("Shared by 2 rules") == 2
    assert chapter.index("ranks second") < chapter.index("contains “widget”")


def test_delayed_reversal_closes_a_rule_after_a_full_block(tmp_path):
    # Use the simulator's records directly, with fictional decisions and no model calls.
    tags, stream, blocks = {}, [], []
    for number in range(1, 8):
        stories = []
        for offset in range(WIDTH):
            uid = len(stream) + 1
            trigger = not offset and number in (1, 2, 5)
            tags[uid] = B if trigger and number < 3 else A
            title = ("Widget" if trigger else "Other") + f" headline {uid}"
            stream.append((uid, title, tags[uid], f"item{uid}", uid))
            stories.append(Story(uid, number, (A, B, C, "entertainment"), .6, False,
                                 (Rule(*WORD),) if trigger else ()))
        blocks.append((stories, 1, 1, 0))
    sample = {}
    for policy in ("guarded", "eager"):
        counts, events, journal = simulate(blocks, tags, 0, policy, trace=True)
        sample[policy] = dict(blocks=counts, events=events, journal=journal)
    html = write_cases(tmp_path / "delayed.html", stream, {m: sample for m in MODELS}).read_text(encoding="utf8")
    guarded = _section(html)
    assert "Promoted after block 4" in guarded and "Retired after block 7" in guarded
    assert "Repair after block 7 · Science and technology → Business" in guarded
    assert "Promoted after block 3" in _section(html, "cpu-eager")


@pytest.mark.parametrize("change", ["stream", "early", "future", "tag", "retirement", "missing", "word"])
def test_reject_unavailable_or_misaligned_feedback(tmp_path, sample, change):
    stream, traces = sample
    history = traces["cpu"]["guarded"]
    if change == "stream":
        stream.reverse()
    elif change == "early":
        history["events"][0]["block"] = 4
    elif change == "future":
        history["events"][0]["block"] = 2
    elif change == "tag":
        history["journal"][0][6] = C
    elif change == "retirement":
        history["events"][1]["channel"] = "repair"
    elif change == "missing":
        history["events"].clear()
    else:
        stream = [(i, "A different headline", *rest) for i, _, *rest in stream]
    out = tmp_path / "bad.html"
    with pytest.raises(ValueError):
        write_cases(out, stream, traces)
    assert not out.exists()
