from trials import verify_local as local


def test_excludes_all_duplicated_prose_and_retains_missing_leads():
    lead = "A series of storms moved across the whole town early this morning."
    raw = [{"text": lead}, {"text": lead}, {"text": ""}]
    rows = [(1, None, "First title", "a"), (2, None, "Second title", "b"), (3, None, "Fallback", "c")]
    assert len(local.inputs(rows, raw, False)) == 3
    remaining, = local.inputs(rows, raw, True)
    assert remaining[0].endswith("Fallback") and remaining[1] == "c"


def test_local_classifier_uses_isolated_prose_and_original_line(monkeypatch):
    calls = []
    def record(_profiles, key, _q, article, line=0):
        calls.append((key, article[2], line))
        return [article[0], line, [.25]*4, 1]
    monkeypatch.setattr(local, "call", record)
    passage = "An interview with the organizers began after the ceremony on Sunday afternoon."
    uid, elapsed, rows = local.local_rows(None, {}, (19, None, "News"), "Sports\n" + passage)
    assert uid == 19 and elapsed > 0 and len(rows) == 2
    assert calls == [("title", "News", 0), ("passage", passage, 2)]
