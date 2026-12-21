import pytest

from trials import rules_pair as p


def test_question_retains_four_choices_and_original_prompt():
    q = p.questions()
    old = q["repeat"]["criteria"][0]
    new = q["instruction"]["criteria"][0]
    assert new["options"] == old["options"] and len(new["options"]) == 4
    assert new["question"] == old["question"] + " " + p.INSTRUCTION
    assert old["question"] == p.grid.template()["criteria"][0]["question"]
    assert p.INSTRUCTION in (p.HERE / "rules-pair-protocol.md").read_text(encoding="utf8")


def test_route_by_original_pair_and_audit_both_answers():
    data = [[7, "crime"], [8, "disasters"]]
    rows = {7: [7, 0, [.8, .2, 0, 0], 100], 8: [8, 0, [.2, 0, .8, 0], 100]}
    m = dict(discovery=data, validation=data)
    groups = dict(discovery=rows, validation=rows, test=rows)
    assert p.schedule(rows) == [7]
    log = dict(version="v")
    pair = dict(identity=p.identity(log), history=p.recurrent(m, groups), find_ns=1, route_ns=1,
                warm_ns=1, calls=[[k, rows[7]] for k in p.order(7)])
    assert list(p.audit(pair, log, m, groups)["repeat"]) == [7]
    for invalid in (pair["calls"][:1], pair["calls"][::-1], pair["calls"]*2):
        with pytest.raises(ValueError):
            p.audit(dict(pair, calls=invalid), log, m, groups)
    with pytest.raises(ValueError):
        p.recurrent(dict(m, validation=[[7, "sports"]]), groups)
