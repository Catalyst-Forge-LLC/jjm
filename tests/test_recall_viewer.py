"""Synthetic approval timeline tests, including costs and local controller behavior."""
import base64
import hashlib
import json
import re
import shutil
import subprocess

import pytest

from trials import recall_viewer as viewer


@pytest.fixture
def sample():
    models = {}
    for key, sizes in (("june", [50, 25]), ("repeat", [50, 50, 43])):
        paths = {}
        for code in viewer.PATHS:
            rows = []
            for i, n in enumerate(sizes):
                extra = .75 if i and code in ("case", "gap", "random") else 0
                asks = .5 if i and code in ("wait", "selective") else 0
                proposals = 1 if code == "immediate" and not i else asks
                correct = n - 6 + (.25 if code in ("immediate", "wait") and i else 0)
                after = correct + 1 + extra
                rows.append(dict(n=n, correct=correct, after=after, residual=n-after,
                                 edits=1+extra, reviews=round(n*.1)+extra, proposals=proposals,
                                 retired=.25 if asks else 0, active=.5 if i and asks else 0,
                                 machine_s=3, asks=asks, extra=extra,
                                 cards=extra+.75 if code == "case" and i else 0,
                                 declines=.25 if code == "selective" and i else 0, text="private title"))
            paths[code] = dict(name=key+" "+code, blocks=rows)
        models[key] = dict(name=key.title(), n=sum(sizes), paths=paths)
    return dict(seeds=200, models=models)


def _data(html):
    return json.loads(html.split('id="evidence">')[1].split("</script>")[0])


def test_viewer_is_local_and_starts_with_deferred_vs_immediate(tmp_path, sample):
    path = tmp_path / "recall.html"
    sample["models"]["repeat"]["name"] = "</script><script>bad()"
    assert viewer.write_viewer(path, sample) == path
    html = path.read_text(encoding="utf8")
    assert "private title" not in html and "<script>bad()" not in html and 'src="' not in html
    assert "innerHTML" not in html and "default-src 'none'" in html
    assert "No rules were deployed." in html and "Fabio Gasparetti" in html and "CC BY 4.0" in html
    assert list(_data(html)["june"]["paths"]) == ["base", "immediate", "wait", "case", "random", "gap", "selective"]
    for menu, code in (("model", "june"), ("choice", "wait"), ("reference", "immediate")):
        nearby = html.split(f'<select id="{menu}">')[1].split("</select>")[0]
        assert re.findall(r'value="(\w+)" selected', nearby) == [code]
    for tag in ("script", "style"):
        embedded = html.split(f"<{tag}>")[1].split(f"</{tag}>")[0]
        digest = base64.b64encode(hashlib.sha256(embedded.encode()).digest()).decode()
        assert f"{tag}-src 'sha256-{digest}'" in html
    assert "/* include timeline.js */" not in html
    assert re.findall(r'data-delay="(\d+)"', html) == ["0", "30", "120"]
    with pytest.raises(FileExistsError):
        viewer.write_viewer(path, sample)


def test_card_count_includes_regular_queue_without_charging_a_second_check(sample):
    block = sample["models"]["june"]["paths"]["case"]["blocks"][-1]
    assert viewer._block(block, "case")["cards"] == 1.5
    assert viewer._block(block, "case")["reviews"] == 2.75
    del block["cards"]
    assert viewer._block(block, "case")["cards"] == .75
    assert viewer._block(block, "random")["cards"] == 0


@pytest.mark.parametrize("bad", ["few_cards", "many_cards", "random_cards", "stream", "path", "n", "residual", "nan", "fraction", "budget", "extra",
                                "asks", "declines", "charge"])
def test_reject_invalid_counts_and_unmatched_checks(tmp_path, sample, bad):
    stream = sample["models"]["june"]
    paths = stream["paths"]
    case = paths["case"]["blocks"][-1]
    if bad == "few_cards":
        case["cards"] = .5
    elif bad == "many_cards":
        case["cards"] = 3
    elif bad == "random_cards":
        paths["random"]["blocks"][-1]["cards"] = 1
    elif bad == "stream":
        del sample["models"]["repeat"]
    elif bad == "path":
        del paths["gap"]
    elif bad == "n":
        stream["n"] += 1
    elif bad == "residual":
        case["residual"] += .5
    elif bad == "nan":
        case["machine_s"] = float("nan")
    elif bad == "fraction":
        case["n"] = 25.5
    elif bad == "budget":
        paths["gap"]["blocks"][-1].update(extra=.5, reviews=2.5)
    elif bad == "extra":
        case["reviews"] -= case["extra"]
    elif bad == "asks":
        paths["wait"]["blocks"][-1]["asks"] = 1.5
    elif bad == "declines":
        paths["selective"]["blocks"][-1]["declines"] = .75
    else:
        case.update(asks=1, proposals=1)
    out = tmp_path / "bad.html"
    with pytest.raises(ValueError):
        viewer.write_viewer(out, sample)
    assert not out.exists()


def _node(script, data):
    result = subprocess.run([shutil.which("node"), "-e", script], text=True, encoding="utf8",
                            input=json.dumps(data), capture_output=True, check=True, timeout=15)
    return json.loads(result.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="Node needed for arithmetic parity")
def test_extra_checks_declines_and_delays_are_charged_once(tmp_path, sample):
    html = viewer.write_viewer(tmp_path / "costs.html", sample).read_text(encoding="utf8")
    paths = [(code, p["blocks"]) for model in _data(html).values() for code, p in model["paths"].items()]
    script = html.split("<script>")[1].split("</script>")[0] + """
const data = JSON.parse(require("fs").readFileSync(0, "utf8"));
console.log(JSON.stringify(data.rates.flatMap(r => data.paths.flatMap(([code,p]) => cumulative(p, r, code)))));
"""
    rates = [dict(reviews=15, edits=30, residual=180, proposals=60, retired=30, asks=0, reading=0),
             dict(reviews=15, edits=30, residual=180, proposals=60, retired=30, asks=75, reading=40),
             dict(reviews=0, edits=4, residual=0, proposals=120, retired=0, asks=10, reading=120)]
    expected = []
    for rate in rates:
        for code, blocks in paths:
            for i, block in enumerate(blocks):
                counts = {key: sum(row[key] for row in blocks[:i+1]) for key in viewer.FIELDS}
                counts["active"] = block["active"]
                human = sum(rate[key]*counts[key] for key in ("reviews", "edits", "residual", "proposals", "retired"))
                counts["reading"] = counts["cards"] if code == "case" else 0
                human += rate["reading"]*counts["reading"]
                delay = rate["asks"]*counts["asks"]
                expected.append(dict(**counts, human=human/60, delay=delay/60, machine=counts["machine_s"]/60,
                                     serial=(human+delay+counts["machine_s"])/60,
                                     raw=100*counts["correct"]/counts["n"], post=100*counts["after"]/counts["n"]))
    for actual, reference in zip(_node(script, dict(paths=paths, rates=rates)), expected, strict=True):
        assert actual == pytest.approx(reference)


@pytest.mark.skipif(not shutil.which("node"), reason="Node needed for controller tests")
def test_pair_presets_different_stream_lengths_and_serial_only_delay(tmp_path, sample):
    html = viewer.write_viewer(tmp_path / "timeline.html", sample).read_text(encoding="utf8")
    page = dict(ids=re.findall(r' id="(\w+)"', html), streams=_data(html),
                fields=re.findall(r'<input id="(\w+)" type="number"[^>]*value="(\d+)"', html),
                pairs=re.findall(r'data-pair="([^"]+)"', html))
    harness = """
const {ids, streams, fields, pairs} = JSON.parse(require("fs").readFileSync(0, "utf8"));
const assert = require("node:assert/strict");
const el = () => ({children:[],append(...items){this.children.push(...items)}, replaceChildren(){this.children=[]},
                   setAttribute(k,v){this[k]=v}});
const ui = Object.fromEntries(ids.map(k=>[k,el()]));
const buttons = pairs.map(pair=>({...el(),dataset:{pair}}));
const delays = ["0","30","120"].map(delay=>({...el(),dataset:{delay}}));
const document = {getElementById:k=>ui[k], createElement:el, createElementNS:el,
                  querySelectorAll:selector=>selector==="[data-delay]" ? delays : buttons};
ui.evidence.textContent=JSON.stringify(streams);
ui.choice.options=ui.reference.options=Object.keys(streams.june.paths).map(value=>({value}));
ui.model.value="june"; ui.choice.value="wait"; ui.reference.value="immediate"; ui.measure.value="human";
ui.block.valueAsNumber=2; ui.block.max="2";
ui.block.stepDown=()=>ui.block.valueAsNumber--; ui.block.stepUp=()=>ui.block.valueAsNumber++;
ui.inputs.reset=()=>{for(const [k,v] of fields) ui[k].valueAsNumber=Number(v)};
ui.inputs.reset();
ui.inputs.checkValidity=()=>ui.asks.valueAsNumber>=0;
SCRIPT
assert.equal(ui.rows.children.length,7);
assert.equal(ui.reading.valueAsNumber,0);
assert.match(ui.through.textContent,/75 headlines/);
assert.equal(ui.humanDiff.textContent,"−0.38 min");
const before=ui.human.textContent;
delays[2].onclick();
assert.equal(ui.asks.valueAsNumber,120);
assert.equal(delays[2]["aria-pressed"],true);
assert.equal(ui.human.textContent,before);
assert.equal(ui.serialDiff.textContent,"+0.63 min");
ui.model.value="repeat"; ui.model.onchange();
assert.equal(ui.block.valueAsNumber,3);
assert.equal(ui.last.textContent,"Block 3");
assert.equal(ui.history.children.length,3);
assert.match(ui.through.textContent,/143 headlines/);
ui.prev.onclick(); ui.prev.onclick();
assert.match(ui.through.textContent,/50 headlines/);
ui.next.onclick();
buttons.find(b=>b.dataset.pair==="case gap").onclick();
assert.equal(ui.lineA.textContent,"repeat case");
assert.equal(ui.lineB.textContent,"repeat gap");
assert.match(ui.summaryNote.textContent,/Extra checks 0.75 vs 0.75/);
const controls=()=>ui.rows.children.slice(4,6).map(row=>row.children.slice(1).map(cell=>cell.textContent));
const originalControls=controls();
assert.equal(ui.humanDiff.textContent,"0 min");
ui.reading.valueAsNumber=40; ui.inputs.oninput();
assert.equal(ui.humanDiff.textContent,"+1 min");
assert.equal(ui.serialDiff.textContent,"+1 min");
assert.deepEqual(controls(),originalControls);
buttons.find(b=>b.dataset.pair==="case random").onclick();
assert.equal(ui.humanDiff.textContent,"+1 min");
assert.equal(ui.serialDiff.textContent,"+1 min");
ui.asks.valueAsNumber=-1; ui.inputs.oninput();
assert.equal(ui.problem.hidden,false);
assert.equal(ui.metrics.hidden,true);
ui.restore.onclick();
assert.equal(ui.asks.valueAsNumber,0);
assert.equal(ui.reading.valueAsNumber,0);
assert.equal(ui.humanDiff.textContent,"0 min");
assert.equal(ui.serialDiff.textContent,"0 min");
assert.equal(ui.metrics.hidden,false);
console.log(JSON.stringify(ui.app.hidden));
"""
    assert _node(harness.replace("SCRIPT", html.split("<script>")[1].split("</script>")[0]), page) is False
