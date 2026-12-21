"""Check the simulation viewer against small, synthetic batches without a browser."""
import base64
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from trials import feedback_viewer as viewer


@pytest.fixture
def sample():
    models = {}
    for i, classifier in enumerate(viewer.MODELS):
        paths = {}
        for j, key in enumerate(viewer.PATHS):
            blocks = []
            for k, n in enumerate([20, 20, 10]):
                correct = n - 5 + i + (j / 4 if k else 0)
                after = correct + (.5 if k != 1 else -.25)
                blocks.append(dict(n=n, correct=correct, after=after, reviews=n//10, edits=.75,
                                   residual=n-after, proposals=.5 if j and k < 2 else 0,
                                   active=k*.5 if j else 0, retired=.25 if j and k == 2 else 0,
                                   machine_s=i*15 + 2*k + j/10, headline="private text"))
            paths[key] = dict(name=key.title(), blocks=blocks)
        models[classifier] = dict(name=classifier.upper(), paths=paths)
    return dict(n=50, seeds=4, models=models)


def _evidence(html):
    return json.loads(html.split('id="evidence">')[1].split("</script>")[0])


def test_standalone_aggregate_only_viewer(tmp_path, sample):
    out = tmp_path / "study.html"
    sample["models"]["jev"]["name"] = "</script><b>text"
    sample["models"]["cpu"]["paths"]["base"]["name"] = "<Injected>"
    assert viewer.write_viewer(out, sample) == out
    html = out.read_text(encoding="utf8")
    assert "private text" not in html and "</script><b>" not in html and "<Injected>" not in html
    assert _evidence(html)["jev"]["name"] == "</script><b>text"
    assert "default-src 'none'" in html and "innerHTML" not in html and 'src="' not in html
    assert "Fabio Gasparetti" in html and "CC BY 4.0" in html and "No rules were deployed." in html
    for tag in ("script", "style"):
        embedded = html.split(f"<{tag}>")[1].split(f"</{tag}>")[0]
        digest = base64.b64encode(hashlib.sha256(embedded.encode()).digest()).decode()
        assert f"{tag}-src 'sha256-{digest}'" in html
    for key, value in [("model", "cpu"), ("choice", "guarded"), ("reference", "base")]:
        menu = html.split(f'<select id="{key}">')[1].split("</select>")[0]
        assert re.findall(r'value="(\w+)" selected', menu) == [value]
    assert 'id="block" min="1" max="3" value="3"' in html
    with pytest.raises(FileExistsError):
        viewer.write_viewer(out, sample)


@pytest.mark.parametrize("bad", ["empty", "missing", "order", "after", "residual", "edits",
                                 "active", "proposals", "machine_s", "seeds"])
def test_invalid_histories_do_not_write_a_viewer(tmp_path, sample, bad):
    paths = sample["models"]["route"]["paths"]
    blocks = paths["limited"]["blocks"]
    if bad == "empty":
        blocks.clear()
    elif bad == "missing":
        del paths["base"]
    elif bad == "order":
        blocks.reverse()
    elif bad == "after":
        blocks[0].update(after=19, residual=1)
    elif bad == "seeds":
        sample["seeds"] = False
    else:
        blocks[0][bad] = dict(residual=0, active=-1, proposals=2, machine_s=float("nan"), edits=3)[bad]
    out = tmp_path / "invalid.html"
    with pytest.raises(ValueError):
        viewer.write_viewer(out, sample)
    assert not out.exists()


def _node(script, data):
    result = subprocess.run([shutil.which("node"), "-e", script], text=True, encoding="utf8",
                            input=json.dumps(data), capture_output=True, check=True, timeout=15)
    return json.loads(result.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="Node needed for calculation test")
def test_every_prefix_matches_independent_counts_and_costs(sample):
    source = Path(viewer.__file__).with_suffix(".js").read_text(encoding="utf8") + """
const {rates, paths} = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify(rates.flatMap(r => paths.flatMap(p => cumulative(p, r)))));
"""
    rates = [
        dict(reviews=15, edits=30, residual=180, proposals=60, retired=30),
        dict(reviews=0, edits=0, residual=0, proposals=0, retired=0),
        dict(reviews=20, edits=15, residual=500, proposals=40, retired=25)]
    paths = [path["blocks"] for m in sample["models"].values() for path in m["paths"].values()]
    expected = []
    for costs in rates:
        for blocks in paths:
            for i, block in enumerate(blocks):
                totals = {key: sum(b[key] for b in blocks[:i+1]) for key in viewer.COUNTS}
                totals["active"] = block["active"]
                n = totals["n"]
                human = sum(v * totals[k] for k, v in costs.items()) / 60
                expected.append(dict(**totals, raw=100*totals["correct"]/n, post=100*(1-totals["residual"]/n),
                                     human=human, machine=totals["machine_s"]/60, serial=human+totals["machine_s"]/60))
    actual = _node(source, dict(rates=rates, paths=paths))
    for row, ref in zip(actual, expected, strict=True):
        assert row == pytest.approx(ref)


@pytest.mark.skipif(not shutil.which("node"), reason="Node needed for controller test")
def test_block_model_strategy_and_cost_controls(tmp_path, sample):
    html = viewer.write_viewer(tmp_path / "viewer.html", sample).read_text(encoding="utf8")
    page = dict(ids=re.findall(r' id="(\w+)"', html), models=_evidence(html),
                fields=re.findall(r'<input id="(\w+)" type="number"[^>]*value="(\d+)"', html))
    harness = """
const {ids, models, fields} = JSON.parse(require("fs").readFileSync(0, "utf8"));
const assert = require("node:assert/strict");
const el = () => ({children:[], append(...items){this.children.push(...items)}, replaceChildren(){this.children=[]},
  setAttribute(k,v){this[k]=v}});
const ui = Object.fromEntries(ids.map(id => [id,el()]));
const document = {getElementById:key=>ui[key], createElement:el, createElementNS:el};
ui.model.value = "cpu"; ui.choice.value = "guarded"; ui.reference.value = "base"; ui.measure.value = "human";
ui.choice.options = ui.reference.options = Object.keys(models.cpu.paths).map(value => ({value}));
ui.block.valueAsNumber=3; ui.block.max="3";
ui.block.stepDown = () => ui.block.valueAsNumber--; ui.block.stepUp = () => ui.block.valueAsNumber++;
ui.inputs.reset = () => {for(const [k, v] of fields) ui[k].valueAsNumber = Number(v)};
ui.inputs.reset();
ui.inputs.checkValidity = () => ui.edits.valueAsNumber >= 0;
ui.evidence.textContent = JSON.stringify(models);
SCRIPT
assert.equal(ui.next.disabled, true);
assert.equal(ui.history.children.length, 3);
assert.equal(ui.rows.children.length, 6);
assert.equal(fmt(.00005), "<0.01");
assert.equal(fmt(0), "0");
assert.equal(ui.work.children.length, 5);
assert.equal(ui.raw.textContent, "73%");
assert.equal(ui.rawDiff.textContent, "+3 pts");
assert.equal(ui.post.textContent, "74.5%");
assert.match(ui.summaryNote.textContent, /averaged 1 for Guarded/);
assert.match(ui.humanDiff.textContent, /−3.38 min/);
ui.prev.onclick(); ui.prev.onclick();
assert.equal(ui.prev.disabled,true);
assert.equal(ui.rawDiff.textContent,"0 pts");
assert.match(ui.period.textContent,/20 headlines/);
ui.next.onclick();
ui.model.value="route"; ui.model.onchange();
ui.choice.value="limited"; ui.choice.onchange();
ui.reference.value="frozen"; ui.reference.onchange();
ui.measure.value="raw"; ui.measure.onchange();
assert.match(ui.through.textContent,/ROUTE .*40 headlines/);
assert.equal(ui.rawDiff.textContent,"−0.63 pts");
assert.equal(ui.lineA.textContent,"Limited");
assert.equal(ui.lineB.textContent,"Frozen");
assert.match(ui.point.textContent,/block 2 .*pts/);
const prev=ui.human.textContent;
ui.edits.valueAsNumber=-1; ui.inputs.oninput();
assert.equal(ui.metrics.hidden,true);
assert.equal(ui.problem.hidden,false);
ui.edits.valueAsNumber=0; ui.inputs.oninput();
assert.notEqual(ui.human.textContent,prev);
assert.equal(ui.rawDiff.textContent,"−0.63 pts");
ui.restore.onclick();
assert.equal(ui.human.textContent,prev);
assert.equal(ui.metrics.hidden,false);
console.log(JSON.stringify(ui.app.hidden));
"""
    assert _node(harness.replace("SCRIPT", html.split("<script>")[1].split("</script>")[0]), page) is False
