from trials import evidence_data as d


def test_candidate_window_uses_usable_distinct_lines_and_original_locations():
    paragraph = "The team described the findings in detail at the annual meeting last week."
    body = "\n".join(["Health", "Image: " + paragraph, paragraph, paragraph,
                      *[f"{paragraph} Part {i}." for i in range(7)]])
    assert [i for i, _ in d.passages(body)] == [3, 5, 6, 7, 8]
    assert d.passages(body, 1) == [(3, paragraph)]
    assert len(d.passages(paragraph * 10)[0][1]) <= 320
    assert not d.passages("Science and technology\n{{source}}\n")


def test_new_sample_disjoint_from_earlier_test_manifests():
    import json
    desk = json.loads(d.desk_data.MANIFEST.read_bytes())
    prior = json.loads(d.wiki_data.MANIFEST.read_bytes())
    current = json.loads(d.MANIFEST.read_bytes())
    assert current["plan"] == d.PLAN and current["train"] == prior["train_digest"]
    ids = {r[0] for r in current["sample"]}
    assert len(ids) == d.N == 163
    assert ids.isdisjoint(r[0] for r in desk["sample"] + prior["test"])
    for _, _, day, _, candidates in current["sample"]:
        assert 2013 <= int(day[:4]) <= 2014
        assert 1 <= len(candidates) <= d.LIMIT
        assert sorted(set(n for n, _ in candidates)) == [n for n, _ in candidates]
    assert len({tuple(d.order(i, ids)) for i in range(3)}) == 3

def test_extraction_change_invalidates_training_digest():
    from datetime import date

    row = (1, date(2012, 1, 1), "A title", "health")
    body = "Researchers presented their study to an audience on Friday at the annual meeting."
    # Earlier manifest entries include a null when the title alone was used.
    assert d.training_digest([row], [{"text": "Health"}]) == d.fingerprint(
        [d.wiki_data.identity(row) + [None]])
    assert d.training_digest([row], [{"text": body}]) != d.training_digest([row], [{"text": body + " New."}])
