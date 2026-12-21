import json

import pytest

from trials import evidence_data, verify_data as d


def article(title, year, *categories, body=""):
    return dict(title=title, date=f"{year}-01-01", categories=list(categories), text=body)


def test_periods_are_whole_components_before_label_exclusions():
    rows = [
        article("Alpine rescue helicopter search", 2019, "sports"),
        article("Alpine rescue helicopter search continues", 2020, "health"),  # veto a neighbor
        article("Council chairs schedule election", 2017, "politics and conflicts"),
        article("Council chairs schedule election update", 2019, "politics and conflicts"),
        article("Stadium", 2012, "sports"),
        article("STADIUM!", 2019, "sports"),  # one word evades the near-duplicate test
        article("First selection", 2014, "sports"),
        article("Second selection", 2018, "sports"),
        article("Fire investigation", 2021, "crime and law", "disasters and accidents"),
        article("Mixed report", 2016, "sports", "economy and business"),
        article("Historic boat race", 2013, "sports", "europe"),
        article("Detectives raid warehouse", 2016, "crime and law"),
        article("Detectives raid warehouse again", 2017, "crime and law"),
        article("Forest rain flooding", 2021, "disasters and accidents"),
        article("Forest rain flooding worsens", 2021, "disasters and accidents")]
    train, calibration, test = d.partition(rows)
    assert [[(uid, tag) for uid, _, _, tag in part] for part in (train, calibration, test)] == [
        [(11, "sports")], [(13, "crime")], [(14, "disasters")]]
    assert d.entry(test[0], rows)[-1] == []


def test_source_lines_reject_joined_headings_and_keep_distinct_bounded_prose():
    text = "An independent panel presented a summary of the findings on Thursday evening."
    bad = ["Politics and conflicts" + text, "Crime__AND law:" + text, "Disasters &amp;#32;and accidents" + text,
           "SPORTS" + text, "Health" + text, "__NOTOC__" + text, "www.example.org " + text, "[[" + text + "]]"]
    assert d.passages("\n".join(bad)) == []
    assert d.passages(None) == []
    body = ["Sports", text, text] + [f"{text} Item {n}. " + text * 9 for n in range(6)]
    lines = d.passages("\n".join(body))
    assert [n for n, _ in lines] == [2, 4, 5, 6, 7]
    assert all(len(t) <= 320 for _, t in lines)


def test_checked_manifest_keeps_new_sections_and_disjoint_stories():
    data = json.loads(d.MANIFEST.read_bytes())
    assert data["plan"] == d.PLAN and data["train_n"] == d.TRAIN_N
    assert d.fingerprint(data) == "8fc768d1cfa3c2a47811e388967c8bdd6292f9805c48fded38615c181f6f4923"
    assert list(d.OPTIONS) == ["politics", "crime", "disasters", "sports"]
    assert [o["description"] for o in d.CRITERION["options"]] == list(d.OPTIONS.values())
    assert d.SECTIONS.keys().isdisjoint(d.wiki_data.SECTIONS)
    previous = (json.loads(d.wiki_data.MANIFEST.read_bytes())["test"]
                + json.loads(d.desk_data.MANIFEST.read_bytes())["sample"]
                + json.loads(evidence_data.MANIFEST.read_bytes())["sample"])
    ids = {row[0] for row in previous}
    for name, count in (("calibration", d.CALIBRATION_N), ("test", d.N)):
        sample = data[name]
        assert len(sample) == count and d.fingerprint(sample) == data[name + "_digest"]
        assert {r[1] for r in sample} == set(d.OPTIONS)
        for uid, _, day, _, lines in sample:
            assert uid not in ids
            ids.add(uid)
            year = int(day[:4])
            assert (year in (2016, 2017) if name == "calibration" else year >= 2019)
            assert len(lines) <= d.LIMIT and [i for i, _ in lines] == sorted({i for i, _ in lines})
    assert sum(not row[4] for row in data["calibration"]) == 1


def test_rejects_changed_passages_in_every_partition(tmp_path, monkeypatch):
    line = "An independent panel presented a summary of the findings on Thursday evening."
    raw = [article(f"Headline {i}", year, tag, body=line)
           for i, (year, tag) in enumerate((y, t) for y in (2013, 2017, 2019) for t in d.SECTIONS)]
    for key in ("TRAIN_N", "CALIBRATION_N", "N"):
        monkeypatch.setattr(d, key, len(d.OPTIONS))
    monkeypatch.setattr(d.wiki_data, "records", lambda archive: raw)
    monkeypatch.setattr(d, "MANIFEST", tmp_path / "manifest.json")
    manifest, *_ = d.split(None, freeze=True)
    d.MANIFEST.write_text(json.dumps(manifest), encoding="utf8")
    assert d.split(None)[0] == manifest
    for index in (0, 4, 8):
        raw[index]["text"] = line + " This report was updated."
        with pytest.raises(ValueError, match="revisions changed"):
            d.split(None)
        raw[index]["text"] = line
