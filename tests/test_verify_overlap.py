from trials.verify_overlap import check


def test_match_earlier_splits_but_ignore_section_headers():
    body = "One bird in the field decided that the length of the day was too short for flying."
    raw = [{"text": f"Politics and conflicts{body}\n{body}"} for _ in range(4)]
    out = check([(1,)], [(2,)], [(3,), (4,)], raw)
    assert out["test_train_pairs"] == out["test_calibration_pairs"] == 2
    assert out["test_test_pairs"] == 1 and out["normalized_exact_pairs"] == 5
    assert all(p["test_line"] == p["other_line"] == 2 for p in out["pairs"])
