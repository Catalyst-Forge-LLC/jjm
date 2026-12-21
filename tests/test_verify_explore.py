from trials.verify_explore import alerts, priority_draws


def test_no_rereads_or_labels_for_alerts():
    titles = {i: [.2, .2, .5, .1] for i in [5, 2, 1]}
    local = {i: {0: [i, 0, w, 1], 8: [i, 8, w, 1]} for i, w in titles.items()}
    del local[1][8]
    models = dict(change=dict(classes=["same"], coef=[[0]*14], intercept=[0]))
    assert alerts(titles, local, models) == [2, 5, 1]


def test_uniform_impact_preserves_the_same_work():
    risks = {i: i/25 for i in range(25)}
    assert priority_draws({10}, risks, 0, 12, 10)["faster"] == 0
    assert priority_draws({10}, risks, 25, 12, 10)["mean_saved_s"] == 0.
    assert priority_draws({1}, risks, 4, 1, 30) == priority_draws({1}, risks, 4, 1, 30)
