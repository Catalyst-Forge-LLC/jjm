import pytest

from trials.evidence_run import decide


def trial(method, top):
    calls, reads = [], []
    first = "City officials discussed the new manufacturing plan with industry leaders today."
    other = "The local hospital described new findings about the long-term treatment today."
    article = (8, None, "Title")

    def read():
        reads.append(8)
        return "Health\n" + first + "\n" + other

    def infer(profile, text):
        calls.append((profile, text))
        if profile == "cpu":
            return dict(selected="business", top_mass=top, margin=top-.2,
                        weights=dict(business=top, health=.2, technology=.08, entertainment=.72-top))
        if profile == "passage":
            return dict(weights=dict(business=.6, health=.3) if text == first else dict(business=.1, health=.8))
        return dict(selected="health", top_mass=.8, margin=.7)

    result = decide(method, article, read, infer)
    assert bool(result.line) == bool(reads)
    assert len(reads) <= 1
    assert result.calls == sum(p == "jev" for p, _ in calls)
    if result.calls:
        expected = {0: "Title", 2: "Title\n\n"+first, 3: "Title\n\n"+other}
        assert calls[-1] == ("jev", expected[result.line])
    return result


def test_policy_can_seek_counterevidence_and_only_opens_when_needed():
    for code in "AFPTRL":
        assert trial(code, .70).line == {"L": 2, "P": 3}.get(code, 0)
        assert trial(code, .69).line == {"L": 2, "F": 2, "T": 0}.get(code, 3)
    assert trial("R", .70).choice == "business"
    assert trial("R", .69).choice == "health"
    assert trial("A", .69).gaps == pytest.approx([.3, .7])
    assert trial("X", .69).line == trial("X", .70).line


def test_require_readable_evidence_and_earliest_tie():
    body = "The article was accompanied by extensive new data from the study team this week."
    def infer(profile, text):
        return dict(selected="health", top_mass=.6, margin=.4,
                    weights=dict(business=.2, health=.6, technology=.1, entertainment=.1))

    article = (1, None, "Title")
    with pytest.raises(ValueError, match="Missing"):
        decide("A", article, lambda: "Health", infer)
    assert decide("A", article, lambda: body+"\n"+body+" More.", infer).line == 1
