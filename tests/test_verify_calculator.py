"""Synthetic queue, budget and labor checks. No models or browser are needed."""
import base64
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from trials import verify_calculator as calculator
from trials.verify_work import cost, priority_ids


@pytest.fixture
def sample():
    n = 198
    methods = {}
    priority = priority_ids(range(n))
    for i, k in enumerate("TAMCGD"):
        flags = [[int((j + i) % (i+3) == 0), int(j in priority)] for j in range(n)]
        queues = {q: flags[offset:] + flags[:offset] for q, offset in zip(calculator.QUEUES, (0, 2, 7, 15))}
        methods[k] = dict(name="Method " + k, machine_s=30+i, wrong=sum(x for x, _ in flags),
                          calls=n if k in "TA" else n+20, reads={"T": 0, "A": 80, "M": 20}.get(k, n),
                          queues=queues)
    return dict(n=n, budget=20, methods=methods)


def test_standalone_report_limits_data_and_starts_with_frozen_pair(tmp_path, sample):
    out = tmp_path / "verification.html"
    sample["methods"]["M"].update(name="</script><b>", private="story contents")
    assert calculator.write_calculator(out, sample) == out
    html = out.read_text(encoding="utf8")
    assert "story contents" not in html and "</script><b>" not in html and 'src="' not in html
    assert "default-src 'none'" in html and 'value="20"' in html
    for tag in ("script", "style"):
        content = html.split(f"<{tag}>")[1].split(f"</{tag}>")[0]
        digest = base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()
        assert f"{tag}-src 'sha256-{digest}'" in html
    for key, value in [("choice","G"), ("reference","T"), ("queue","risk"), ("refQueue","mixed")]:
        menu = html.split(f'<select id="{key}">')[1].split("</select>")[0]
        assert re.findall(r'value="(\w+)" selected', menu) == [value]
    with pytest.raises(FileExistsError):
        calculator.write_calculator(out, sample)


@pytest.mark.parametrize("bad", ["short", "missing", "changed", "count", "time", "priority"])
def test_bad_queues_and_counts_do_not_write_html(tmp_path, sample, bad):
    method = sample["methods"]["T"]
    queues = method["queues"]
    if bad == "short":
        queues["gap"].pop()
    elif bad == "missing":
        queues.pop("risk")
    elif bad == "changed":
        queues["value"][0] = [queues["value"][0][0], 1-queues["value"][0][1]]
    elif bad == "count":
        method["reads"] = 199
    elif bad == "time":
        method["machine_s"] = float("nan")
    else:
        for flags in queues.values():
            for pair in flags:
                pair[1] = 0
    out = tmp_path / "bad.html"
    with pytest.raises(ValueError):
        calculator.write_calculator(out, sample)
    assert not out.exists()


def _node(script, data):
    result = subprocess.run([shutil.which("node"), "-e", script], text=True, encoding="utf8",
                            capture_output=True, input=json.dumps(data), check=True, timeout=15)
    return json.loads(result.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="Node needed for arithmetic parity")
def test_all_methods_and_review_orders_match_the_python_scenario_model(sample):
    script = Path(calculator.__file__).with_suffix(".js").read_text(encoding="utf8") + """
const {methods, scenarios} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(scenarios.flatMap(input => Object.values(methods).flatMap(method =>
  Object.keys(method.queues).map(q => estimate(method, q, input))))));
"""
    scenarios = []
    expected = []
    for reviews, extra, fetch, fix, spoil in [(20, 0, 0, .8, .02), (20, 720, .25, .8, .02),
                                             (0, 720, 1, 1, 0), (198, 0, 0, 1, 0), (198, 720, 0, 0, 1)]:
        rates = dict(fix_rate=fix, spoil_rate=spoil, correction_s=30, review_s=15, downstream_s=180)
        scenarios.append(dict(reviews=reviews, fetch_s=fetch, extra_s=extra, **rates))
        for row in sample["methods"].values():
            for flags in row["queues"].values():
                wrong = {i for i, (error, _) in enumerate(flags) if error}
                priority = {i for i, (_, important) in enumerate(flags) if important}
                result = cost(wrong, list(range(len(flags))), reviews, priority, extra=extra,
                              machine_s=row["machine_s"], **rates)
                result.pop("fit_s")
                result["retrieval_s"] = row["reads"] * fetch
                result["serial_s"] += result["retrieval_s"]
                result["accuracy"] = 100 * (1 - result["unrepaired"] / sample["n"])
                expected.append(result)
    actual = _node(script, dict(methods=sample["methods"], scenarios=scenarios))
    for metrics, reference in zip(actual, expected, strict=True):
        assert {key: metrics[key] for key in reference} == pytest.approx(reference)


@pytest.mark.skipif(not shutil.which("node"), reason="Node needed for controller tests")
def test_switch_queue_independently_and_charge_priority_without_reranking(tmp_path, sample):
    html = calculator.write_calculator(tmp_path / "offline.html", sample).read_text(encoding="utf8")
    page = dict(ids=re.findall(r' id="(\w+)"', html), pairs=re.findall(r'data-pair="([^"]+)"', html),
                fields=re.findall(r'<input id="(\w+)" type="number"[^>]*value="(\d+)"', html),
                methods=sample["methods"])
    harness = """
const {ids, pairs, fields, methods} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const el = () => ({children:[], append(k) {this.children.push(k)}, replaceChildren() {this.children=[]},
                   setAttribute(k,v) {this[k]=v}});
const buttons = pairs.map(pair => ({...el(), dataset:{pair}}));
const ui = Object.fromEntries(ids.map(id => [id,el()]));
const document = {getElementById:k=>ui[k], createElement:el, querySelectorAll:()=>buttons};
ui.evidence.textContent = JSON.stringify(methods);
ui.queue.options = Object.keys(methods.G.queues).map(value=>({value}));
ui.measure.value = 'human_s';
ui.measure.selectedOptions = [{textContent:'Human minutes'}];
for (const [key, value] of fields) ui[key].value = value;
ui.inputs.querySelector = () => null;
ui.inputs.querySelectorAll = () => fields.map(([id]) => ({id, valueAsNumber:Number(ui[id].value)}));
ui.choice.value = 'G'; ui.queue.value = 'risk';
ui.reference.value = 'T'; ui.refQueue.value = 'mixed';
SCRIPT
const snapshot = () => [ui.choice.value,ui.queue.value,ui.reference.value,ui.refQueue.value,
                        ui.human.textContent,ui.accuracy.textContent];
require('node:assert/strict').equal(ui.accessNote.textContent, '198 vs 0 bodies opened · 218 vs 198 JEV calls');
const states = [snapshot()];
buttons.find(b => b.dataset.pair === 'G value G risk').onclick();
states.push(snapshot());
ui.priority.onclick();
states.push(snapshot());
ui.swap.onclick();
states.push(snapshot());
ui.rows.children[0].children[2].children[0].onclick();
states.push(snapshot());
console.log(JSON.stringify(states));
"""
    states = _node(harness.replace("SCRIPT", html.split("<script>")[1].split("</script>")[0]), page)
    assert [s[:4] for s in states] == [
        ["G", "risk", "T", "mixed"], ["G", "value", "G", "risk"], ["G", "value", "G", "risk"],
        ["G", "risk", "G", "value"], ["T", "gap", "G", "value"]]
    assert states[1][4] != states[2][4] and states[1][5] == states[2][5]
