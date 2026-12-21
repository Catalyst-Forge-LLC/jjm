from trials import rules_pair_scores as p, rules_review
from trials.rules_draft import approved


def test_editorial_proposal_identifies_scope_and_keeps_test_private(tmp_path):
    manifest = {"discovery": [[14833, "crime"]], "validation": [[18312, "crime"]],
                "test": [[22, "politics"]]}
    rows = {k: {uid: [uid, 0, [.7, .3, 0, 0], 1] for uid, _ in cases} for k, cases in manifest.items()}
    titles = {14833: "Earlier example", 18312: "Later example", 22: "Keep test private"}
    packet = p.packet(manifest, rows, titles)
    html = rules_review.write_review(tmp_path / "pair.html", packet).read_text(encoding="utf8")
    assert "Keep test private" not in html and "Later example" in html
    assert "assistant drafted" in html and "1 of 1" in html
    for action in rules_review.ACTIONS:
        data = dict(study=packet["study"], decisions=[dict(id="P01", decision=action, note="")])
        assert bool(approved(packet, data)) == (action == "approve")

def test_actual_pair_preserves_controls_and_costs(monkeypatch):
    monkeypatch.setattr("trials.verify_uncertainty.DRAWS", 15)
    read = p.d.read
    results = p.score(read(p.MANIFEST), read(p.d.LOGS["jev"]), read(p.engine.RUNS["jev"]), read(p.pair.LOG))
    assert results["triggered"] == 198
    assert results["repeat"]["batch"]["hits"] == 364
    assert results["instruction"]["batch"]["hits"] == 366
    assert results["instruction"]["first"]["serial_break_even"] == 13
    assert results["decline"]["approval_s"] == 60
    saved = read(p.MANIFEST.with_name("rules-pair-report.json"))
    for result in (results, saved):
        for k in ("instruction", "repeat"):
            for item in result[k]["paired"].values():
                item.pop("interval")
    assert saved == results
