import json

from trials import verify_grid as grid


def test_all_frozen_pairs_once_and_title_before_any_new_passage():
    m = json.loads(grid.MANIFEST.read_bytes())
    grid.verify_inputs(m)
    for cohort in ["test", "calibration"]:
        runs = [rows for group, slot, rows in grid.schedule(m) if group == cohort]
        ids = {r[0] for r in m[cohort]}
        assert set(runs[0]) == {(i, 0) for i in ids}
        expected = {(r[0], line) for r in m[cohort] for line, _ in r[4]}
        pairs = [pair for rows in runs[1:] for pair in rows]
        assert set(pairs) == expected and len(pairs) == len(expected)


def test_independent_reread_has_no_answer_or_metadata_in_rendering(monkeypatch):
    from datetime import date
    from jjm.compile import render_state

    def predict(profiles, profile, req):
        assert render_state(req["state"]).endswith("\nHeadline\n\nNew passage")
        assert req["state"]["evidence"] == []
        assert req["criteria"] == [grid.CRITERION]
        return dict(weights=dict(zip(grid.OPTIONS, [.1, .55, .1, .25])), selected="crime")

    monkeypatch.setattr(grid, "predict", predict)
    a = (81, date(2021, 1, 3), "Headline")
    assert grid.call(None, "jev", grid.template(), a, 7, "New passage")[:3] == [81, 7, [.1, .55, .1, .25]]
