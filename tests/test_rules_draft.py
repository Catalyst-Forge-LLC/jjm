from copy import deepcopy

import pytest

from trials import rules_draft as d


def fixture():
    history = {k: [(i, None, "appeal hearing", "crime") for i in ids]
               for k, ids in zip(d.EARLY, ([1, 2], [3, 4]))}
    preds = {k: {r[0]: [r[0], 0, [.6, .4, 0., 0.], 1] for r in rows}
             for k, rows in history.items()}
    return d.seal("cpu", [], history, preds, lambda i: ""), history, preds


def test_only_history_enters_drafts_and_examples():
    draft, history, preds = fixture()
    d.validate(draft, "cpu", preds)
    with pytest.raises(ValueError):
        d.seal("cpu", [], dict(history, test=[]), preds, lambda i: "")
    card, = d.packet(draft, history, preds, lambda i: "")["rules"]
    assert "screen" not in card and len(card["examples"]) == 4
    with pytest.raises(ValueError):
        d.validate(draft, "jev", preds)
    bad = deepcopy(draft)
    bad["rules"][0]["condition"]["target"] = "sports"
    with pytest.raises(ValueError):
        d.validate(bad, "cpu", preds)


@pytest.mark.parametrize("action", d.ACTIONS)
def test_only_explicit_approval_enables_a_replay(action):
    draft, *_ = fixture()
    response = dict(study=draft["study"], decisions=[dict(id="R01", decision=action, note="fine")])
    assert d.approved(draft, response) == (["R01"] if action == "approve" else [])
    for bad in (dict(response, study="wrong"), dict(response, decisions=[]),
                dict(response, decisions=response["decisions"]*2)):
        with pytest.raises(ValueError):
            d.approved(draft, bad)


@pytest.mark.parametrize("edit", [dict(id="R02"), dict(decision=True), dict(note="a"*501), dict(extra=1)])
def test_import_is_scope_bound_and_closed(edit):
    draft, *_ = fixture()
    item = dict(id="R01", decision="approve", note="")
    with pytest.raises(ValueError):
        d.approved(draft, dict(study=draft["study"], decisions=[item | edit]))
