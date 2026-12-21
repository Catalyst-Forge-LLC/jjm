import json

from trials.evidence_overlap import overlap


def test_cross_cohort_matching_uses_five_passages_and_reports_no_text():
    a = "One silver telescope recorded the distant moon as it passed through the evening sky."
    b = "Yellow bicycles traveled slowly along the hillside road until they reached the old farmhouse."
    fillers = [f"Unrelated subject {i} with many words about private gardens and birds near the river."
               for i in range(4)]
    raw = [{"text": a.lower().replace(".", "!")},
           {"text": "Health\n\n" + "\n".join(fillers + [a, b])},
           {"text": b + "\n" + a.upper()}]
    report = overlap([(1,)], [(2,), (3,)], raw)
    assert report["counts"]["test"] == {"stories": 2, "passages": 7}
    assert (report["test_train_pairs"], report["test_test_pairs"]) == (2, 1)
    assert report["normalized_exact_pairs"] == 3 and report["affected_test_rows"] == [2, 3]
    assert all(p["common"] == p["union"] > 0 for p in report["pairs"])
    assert [(p["test_row"], p["test_line"], p["other_row"], p["other_line"]) for p in report["pairs"]] == [
        (2, 7, 1, 1), (2, 7, 3, 2), (3, 2, 1, 1)]
    assert "telescope" not in json.dumps(report).lower()


def test_three_shared_shingles_out_of_ten_is_inclusive():
    start = "alpha bravo charlie delta echo foxtrot golf "
    raw = [{"text": start + "hotel india juliet"},
           {"text": start + "kilo lima mike november"},
           {"text": start + "oscar papa quebec romeo sierra"}]
    result = overlap([(2,), (3,)], [(1,)], raw)
    pair, = result["pairs"]
    assert pair["other_row"] == 2
    assert (pair["common"], pair["union"], pair["jaccard"]) == (3, 10, 0.3)
    assert not pair["normalized_exact"]
