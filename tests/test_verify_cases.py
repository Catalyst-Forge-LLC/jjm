"""Local case-viewer tests with fictional text, weights and risk ranks."""
from datetime import date

import pytest

from trials.verify_cases import FILTER_SCRIPT, SCRIPT, STYLE, write_cases
from trials.verify_data import OPTIONS, entry
from trials.verify_policy import METHODS, choice
from trials.desk_calculator import _hash

BODY = """A short byline
First eligible line about the city council & the local teams that met yesterday at the hall.
Short aside
Another eligible line where the story describes a challenge to the result on the following day."""


@pytest.fixture
def example():
    raw = []
    test = []
    grid = {}
    day = date(2020, 1, 2)

    def row(uid, line, key):
        return [uid, line, [.7 if k == key else .1 for k in OPTIONS], 50]

    for uid, tag in enumerate(["politics", "sports", "crime", "sports", "sports"], 1):
        title = f'Example {uid} </summary><script>unsafe()</script>'
        raw.append(dict(title=title, text=BODY if uid != 4 else "No usable text", date=day.isoformat()))
        test.append(entry((uid, day, title, tag), raw))
        grid[uid] = {0: row(uid, 0, "sports")}
        if uid != 4:
            grid[uid][2] = row(uid, 2, "politics" if uid != 5 else "sports")
            grid[uid][4] = row(uid, 4, "crime")

    paths = {}
    for k in METHODS:
        selected = {i: 0 if i == 4 or k == "T" else 4 if k == "C" else 2 for i in grid}
        paths[k] = dict(selected=selected, choices={i: choice(grid[i][line][2]) for i, line in selected.items()})
    paths["G"].update(scores={i: {2: .1, 4: -.05} for i in grid if i != 4},
                      risks={i: i/10 for i in grid},
                      ranking={k: list(reversed(grid)) for k in ("gap", "mixed", "risk", "value")})
    paths["C"]["scores"] = {i: {2: .2, 4: .4} for i in grid if i != 4}
    return raw, {"test": test}, grid, paths


def test_cases_explain_selected_and_alternative_passages(tmp_path, example):
    target = tmp_path / "cases.html"
    assert write_cases(target, *example) == target
    html = target.read_text(encoding="utf8")
    assert "G fixed a miss (1)" in html and "G lost a match (1)" in html
    assert "G changed one miss to another (1)" in html and "G reread without changing (1)" in html
    assert "G and C chose different inputs (4)" in html and "G and C gave different answers (4)" in html
    assert "Another passage matched when G missed (1)" in html
    assert html.index('id="story-1"') < html.index('id="story-4"')
    assert "No eligible passages" in html
    first = html.split('id="story-1"')[1].split("</details>")[0]
    assert "Line 2 · Selected by G" in first and "Line 4 · Selected by C" in first
    assert "G net gain -0.050 · C change 0.400" in first
    assert "Risk #5" in first and "Estimated error risk 0.100" in first
    assert "Crime and law</strong> · Miss" in first
    assert "Politics and conflicts</strong> · Match" in first
    assert "city council &amp; the local teams" in first and "Short aside" not in html
    assert "<script>unsafe()" not in html and "&lt;script&gt;unsafe()" in first
    assert "default-src 'none'" in html and 'src="' not in html and "CC BY 2.5" in html
    assert f"style-src 'sha256-{_hash(STYLE)}'" in html and f"script-src 'sha256-{_hash(SCRIPT)}'" in html
    assert FILTER_SCRIPT in html and "innerHTML" not in html
    with pytest.raises(FileExistsError):
        write_cases(target, *example)


@pytest.mark.parametrize("change", ["title", "passage", "line", "weight", "choice", "ranking", "score", "selection"])
def test_viewer_rejects_misaligned_evidence_before_creating_file(tmp_path, example, change):
    raw, manifest, grid, paths = example
    if change == "title":
        raw[0]["title"] = "Later version"
    elif change == "passage":
        raw[0]["text"] = BODY.replace("council", "officials")
    elif change == "line":
        del grid[1][4]
    elif change == "weight":
        grid[1][2][2][0] = 0.1
    elif change == "choice":
        paths["A"]["choices"][1] = "crime"
    elif change == "ranking":
        paths["G"]["ranking"]["mixed"].pop()
    elif change == "score":
        paths["C"]["scores"][1][2] = float("nan")
    else:
        paths["G"]["selected"][1] = 4
        paths["G"]["choices"][1] = "crime"
    target = tmp_path / "bad.html"
    with pytest.raises(ValueError):
        write_cases(target, raw, manifest, grid, paths)
    assert not target.exists()
