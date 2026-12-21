"""Offline calculator fixtures contain no articles, model calls or measured staff costs."""
import base64
import hashlib
import itertools
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from trials import evidence_calculator as calculator
from trials.desk_cost import break_even, estimate
from trials.evidence_data import BUDGET, N, PLAN


@pytest.fixture
def sample():
    methods = {}
    for i, k in enumerate("TLPAFR"):
        flags = [int(x % (i + 3) == 0) for x in range(N)]
        methods[k] = dict(machine_s=50+i, fit_s=0 if k in "TL" else 5, wrong=sum(flags),
                          reads=0 if k == "T" else N if k in "LP" else 90,
                          calls=90 if k == "R" else N, review_errors=flags)
    return dict(n=N, methods=methods)


def test_standalone_report_omits_other_fields_and_keeps_measured_inputs(tmp_path, sample):
    path = tmp_path / "offline.html"
    sample["methods"]["T"]["private"] = "</script>article text"
    sample["methods"]["P"]["calls"] += 1
    assert calculator.write_calculator(path, sample) == path
    html = path.read_text(encoding="utf8")
    assert "</script>article text" not in html and 'src="' not in html and "default-src 'none'" in html
    saved = json.loads(html.split('id="evidence">')[1].split("</script>")[0])
    assert saved["P"]["calls"] == N + 1
    assert set(saved["T"]) == {"machine_s", "fit_s", "wrong", "calls", "reads", "review_errors"}
    for kind in ("style", "script"):
        text = html.split(f"<{kind}>")[1].split(f"</{kind}>")[0]
        digest = base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()
        assert f"{kind}-src 'sha256-{digest}'" in html
    for menu, key in (("choice", "A"), ("reference", "L")):
        choices = html.split(f'<select id="{menu}">')[1].split("</select>")[0]
        assert re.findall(r'value="(.)" selected', choices) == [key]
        assert set(re.findall(r'value="(.)"', choices)) == set(saved)
    with pytest.raises(FileExistsError):
        calculator.write_calculator(path, sample)


@pytest.mark.parametrize("field,bad", [
    ("reads", N+1), ("reads", -1), ("calls", True), ("calls", -1), ("wrong", 0),
    ("machine_s", 0), ("fit_s", float("nan")), ("review_errors", [0] * (N-1)),
])
def test_bad_inputs_do_not_write_a_partial_page(tmp_path, sample, field, bad):
    path = tmp_path / "bad.html"
    sample["methods"]["A"][field] = bad
    with pytest.raises(ValueError):
        calculator.write_calculator(path, sample)
    assert not path.exists()


def _node(script, data):
    run = subprocess.run([shutil.which("node"), "-e", script], input=json.dumps(data),
                         text=True, encoding="utf8", capture_output=True, check=True, timeout=15)
    return json.loads(run.stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="Node needed for browser math parity")
def test_fetch_cost_only_changes_serial_time_and_respects_the_review_model(sample):
    script = Path(calculator.__file__).with_suffix(".js").read_text(encoding="utf8") + """
const inputs = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(inputs.map(([first, base, input]) => {
  const a = estimate(first, input), b = estimate(base, input);
  return [a, breakEven(a,b,false), breakEven(a,b,true)];
})));
"""
    cases, expected = [], []
    for reviews, fit, fetch in [(0, False, 0), (BUDGET, False, .25), (BUDGET, True, 5), (N, True, 1)]:
        terms = dict(PLAN["assumptions"], reviews=reviews)
        if reviews == N:
            terms.update(fix_rate=1, spoil_rate=0)

        def cost(row):
            caught = sum(row["review_errors"][:reviews])
            return estimate(caught=caught, escaped=row["wrong"]-caught, fit_s=row["fit_s"] if fit else 0,
                            machine_s=row["machine_s"], **terms)

        for first, base in itertools.permutations(sample["methods"].values(), 2):
            a, b = cost(first), cost(base)
            diff = first["reads"] - base["reads"]
            point = (b["serial_s"] - a["serial_s"]) / diff if diff else None
            a["retrieval_s"] = first["reads"] * fetch
            a["serial_s"] += a["retrieval_s"]
            expected.append((a, break_even(a, b), point if point is not None and point >= 0 else None))
            cases.append([first, base, dict(terms, fetch_s=fetch, fit=fit)])
    for result, reference in zip(_node(script, cases), expected, strict=True):
        assert {k: result[0][k] for k in reference[0]} == pytest.approx(reference[0])
        assert result[1:] == pytest.approx(reference[1:])


@pytest.mark.skipif(not shutil.which("node"), reason="Node needed to check controls")
def test_presets_and_retrieval_controls(tmp_path, sample):
    html = calculator.write_calculator(tmp_path / "test.html", sample).read_text(encoding="utf8")
    script = html.split("<script>")[1].split("</script>")[0]
    fixture = dict(ids=re.findall(r' id="(\w+)"', html),
                   fields=re.findall(r'<input (?:type="number" )?id="(\w+)" [^>]*value="(\d+)"', html),
                   pairs=re.findall(r'data-pair="(\w+)"', html), charges=re.findall(r'data-fetch="([\d.]+)"', html),
                   methods=sample["methods"])
    # Simulate the embedded controls in Node. No browser dependencies or external resources.
    harness = """
const {ids, fields, pairs, charges, methods} = JSON.parse(require('fs').readFileSync(0,'utf8'));
const element = () => ({
  children:[], append(node) {this.children.push(node)}, replaceChildren() {this.children=[]},
  setAttribute(k,v) {this[k]=v}
});
const ui = Object.fromEntries(ids.map(id => [id,element()]));
const buttons = pairs.map(pair => ({...element(), dataset:{pair}}));
const fees = charges.map(fetch => ({...element(), dataset:{fetch}}));
const document = {createElement:element, createElementNS:element, getElementById:id=>ui[id],
  querySelectorAll:key=>key==='[data-pair]'?buttons:fees};
ui.evidence.textContent = JSON.stringify(methods);
ui.inputs.querySelector = () => null;
for (const [id,v] of fields) ui[id].value = v;
ui.inputs.querySelectorAll = () => fields.map(([id]) => ({id,valueAsNumber:Number(ui[id].value)}));
ui.choice.value = 'A';
ui.reference.value = 'L';
for (const menu of [ui.choice,ui.reference]) {
  menu.options = Object.keys(methods).map(value=>({value,textContent:value}));
}
SCRIPT
const snapshot = () => [ui.choice.value+ui.reference.value, ui.human.textContent,
                         ui.serial.textContent, ui.summaryNote.textContent];
const states = [snapshot()];
fees.find(b=>b.dataset.fetch==='1').onclick();
states.push(snapshot());
for (const button of buttons) { button.onclick(); states.push(snapshot()); }
ui.swap.onclick();
states.push(snapshot());
console.log(JSON.stringify(states));
"""
    result = _node(harness.replace("SCRIPT", script), fixture)
    assert [row[0] for row in result] == ["AL", "AL", "AL", "AT", "PL", "AF", "RL", "LR"]
    assert result[0][1] == result[1][1] and result[0][2] != result[1][2]
    assert "16 reviewed" in result[0][3] and "90 vs 163 bodies" in result[0][3]
    assert "163 vs 90 JEV calls" in result[-1][3]
