from trials.feedback_reuse import classify


def test_reuse_distinguishes_dormant_rules_from_overlapping_applications():
    rules = [["rule", i] for i in range(4)]
    events = [dict(action="promote", rule=r) for r in rules]
    events.append(dict(action="retire", rule=rules[1]))
    rows = [[1, 2, "a", "b", False, "b", "b", rules[:2], False],
            [2, 3, "a", "b", True, "a", "a", rules[1:3], False],
            [3, 3, "a", "a", True, "b", "b", [], True]]
    counts = classify(events, rows)
    assert counts == dict(proposals=4, unused=1, helpful=1, even=1, harmful=1,
                          changes=2, shared=2, fix_out=1, loss_in=1)
