"""Offline exercise checks. All clicks and timings below are artificial test fixtures."""
import base64
import hashlib
import json
import re
import shutil
import subprocess

import pytest

from trials.desk_review import write_review
from trials.news_timing import OPTIONS

STORIES = [dict(id=11, title="First headline", lead="Example opening."),
           dict(id=4, title="Second headline", lead="")]


def test_standalone_review_excludes_metadata_and_preserves_text(tmp_path):
    text = '</script><img src="remote"> & “quotes”'
    items = [dict(id=7, title=text, lead=text)]
    path = tmp_path / "exercise.html"
    assert write_review(path, items, "study") == path
    assert list(tmp_path.iterdir()) == [path]
    page = path.read_text(encoding="utf8")
    assert text not in page and "default-src 'none'" in page
    assert "<script src" not in page and "innerHTML" not in page and "localStorage" not in page
    assert "Wikinews contributors" in page and "CC BY 2.5" in page
    payload = page.split('id="exercise">')[1].split('</script>')[0]
    assert json.loads(payload) == dict(items=items, manifest_digest="study", options=OPTIONS)
    for kind in ("script", "style"):
        body = page.split(f"<{kind}>")[1].split(f"</{kind}>")[0]
        fingerprint = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        assert f"{kind}-src 'sha256-{fingerprint}'" in page
    with pytest.raises(FileExistsError):
        write_review(path, STORIES, "other")
    assert path.read_text(encoding="utf8") == page


@pytest.mark.parametrize("items", [
    [], STORIES * 2, [dict(STORIES[0], label="health")], [dict(STORIES[0], prediction="business")],
    [dict(STORIES[0], title=" ")], [dict(STORIES[0], id=True)], [dict(STORIES[0], id=2**53)],
    [dict(STORIES[0], lead=None)],
])
def test_refuse_invalid_or_unblinded_items_before_writing(tmp_path, items):
    with pytest.raises(ValueError):
        write_review(tmp_path / "exercise.html", items, "study")
    assert not list(tmp_path.iterdir())


@pytest.mark.skipif(not shutil.which("node"), reason="Node required for offline interaction test")
def test_clock_visibility_partial_resume_and_independent_second_look(tmp_path):
    page = write_review(tmp_path / "fixture.html", STORIES, "test").read_text(encoding="utf8")
    data = page.split('id="exercise">')[1].split("</script>")[0]
    source = page.split("<script>")[1].split("</script>")[0]
    ids = re.findall(r' id="([\w-]+)"', page)
    # Run the embedded script against a minimal clock and DOM. No files or network for JS.
    harness = r"""
const assert = require('node:assert/strict');
let now = 0, blob;
const performance = {now: () => now};
const URL = {createObjectURL(b) { blob = b; return 'blob:test'; }};
const setInterval = () => 1, clearInterval = () => {}, setTimeout = () => {};
const element = () => ({
  children: [], append(node) {this.children.push(node)}, focus() {}, remove() {},
  click() {this.onclick?.({detail: 1})}
});
function openPage() {
  const ui = Object.fromEntries(ids.map(id => [id, element()]));
  ui.exercise.textContent = JSON.stringify(data);
  const document = {body: element(), createElement: element, getElementById: id => ui[id]};
  SCRIPT
  const answer = i => ui.choices.children[i].click();
  const hide = state => { document.hidden = state; document.onvisibilitychange(); };
  const download = async () => { ui.download.click(); return JSON.parse(await blob.text()); };
  const load = async saved => {
    ui.file.files = [new Blob([JSON.stringify(saved)])];
    await ui.file.onchange();
  };
  return {ui, answer, hide, download, load};
}
(async () => {
  let page = openPage();
  assert.equal(page.ui.title.textContent, undefined);
  assert.deepEqual(page.ui.choices.children.map(b => b.textContent), [...Object.values(data.options), 'Defer']);
  now = 8000; page.ui.next.click();
  assert.equal(page.ui.title.textContent, 'First headline');
  assert(page.ui.previous.hidden);
  now += 100; page.ui.reveal.click();
  assert.equal(page.ui.lead.textContent, 'Example opening.');
  now += 350; page.hide(true); page.hide(true);
  now += 5000; page.hide(false); page.answer(4);
  assert(!page.ui.paused.hidden);
  now += 3000; page.ui.resume.click();
  now += 250; page.answer(4);
  const first = {id: 11, choice: 'defer', elapsed_ms: 700, interruptions: 1, lead_opened: true};
  const partial = await page.download();
  assert.deepEqual(partial, {kind: 'jjm.desk-review.v1', manifest_digest: 'test', total: 2,
    responses: [first], corrections: []});
  page = openPage();
  for (const bad of [{manifest_digest: 'other'}, {corrections: [first]},
                     {responses: [{...first, id: 4}]}, {responses: [{...first, elapsed_ms: -1}]},
                     {responses: [{...first, choice: 'unknown'}]}, {responses: [{...first, lead: 'text'}]}]) {
    await page.load({...partial, ...bad});
    assert.match(page.ui.message.textContent, /Could not resume/);
  }
  await page.load(partial);
  now += 4000; page.ui.next.click();
  assert.equal(page.ui.title.textContent, 'Second headline');
  assert(page.ui.reveal.hidden && page.ui.previous.hidden);
  now += 300; page.answer(0);
  const original = await page.download();
  assert.deepEqual(original.responses[1],
    {id: 4, choice: 'business', elapsed_ms: 300, interruptions: 0, lead_opened: false});
  assert.deepEqual(original.corrections, []);
  now += 6000; page.ui.next.click();
  assert.match(page.ui.previous.textContent, /Defer/);
  assert(page.ui.lead.hidden);
  now += 400; page.ui.pause.click();
  now += 1000; page.ui.resume.click();
  now += 25; page.answer(1);
  const partTwo = await page.download();
  assert.deepEqual(partTwo.corrections,
    [{id: 11, choice: 'technology', elapsed_ms: 425, interruptions: 1, lead_opened: false}]);
  page = openPage();
  await page.load(partTwo);
  page.ui.next.click();
  now += 50; page.answer(0);
  const full = await page.download();
  assert(page.ui.next.hidden);
  assert.deepEqual(full.responses, original.responses);
  assert.deepEqual(full.corrections[1], {...original.responses[1], elapsed_ms: 50});
})().catch(err => { console.error(err); process.exitCode = 1; });
"""
    code = f"const data={data}, ids={json.dumps(ids)};\n" + harness.replace("SCRIPT", source)
    subprocess.run(["node", "-"], input=code, text=True, encoding="utf8", check=True, timeout=30)
