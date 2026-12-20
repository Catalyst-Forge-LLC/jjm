"""The downloadable calculator consumes aggregates and must agree with the offline audit."""
import base64
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from trials import desk_calculator as calculator
from trials.desk_cost import break_even, estimate
from trials.desk_data import PLAN


@pytest.fixture
def data():
    n = PLAN["size"]
    methods = {}
    for i, key in enumerate("SHRCEL"):
        errors = [int((x + i) % (i + 2) == 0) for x in range(n)]
        calls = n if key in "HE" else 0 if key in "SC" else 40 + i
        methods[key] = dict(machine_s=0.52 + calls / 4, fit_s=0 if calls == n else 2.4,
                            calls=calls, wrong=sum(errors), review_errors=errors)
    return dict(n=n, methods=methods)


def test_safe_standalone_html_keeps_only_method_numbers(tmp_path, data):
    out = tmp_path / "calculator.html"
    data["methods"]["S"]["private"] = "</script>private text"
    assert calculator.write_calculator(out, data) == out
    html = out.read_text(encoding="utf8")
    assert "private text" not in html and 'src="' not in html
    for field, default in [("choice", "L"), ("reference", "H")]:
        options = html.split(f'<select id="{field}">')[1].split("</select>")[0]
        assert re.findall(r'value="(.)" selected', options) == [default]
        assert re.findall(r'value="(.)"', options) == list(data["methods"])
    for tag in ("style", "script"):
        content = re.search(f"<{tag}>(.*?)</{tag}>", html, re.S).group(1)
        digest = base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()
        assert "'sha256-" + digest + "'" in html
    with pytest.raises(FileExistsError):
        calculator.write_calculator(out, data)


@pytest.mark.skipif(not shutil.which("node"), reason="Node is optional for checking comparison controls")
def test_switch_pair_presets_and_swap_update_reference_and_totals(tmp_path, data):
    html = calculator.write_calculator(tmp_path / "pairs.html", data).read_text(encoding="utf8")
    fixture = {
        "ids": re.findall(r' id="(\w+)"', html),
        "pairs": re.findall(r'data-pair="(\w+)"', html),
        "fields": re.findall(r'<input id="(\w+)" type="number"[^>]+value="(\d+)"', html),
        "methods": data["methods"],
    }
    # Exercise the embedded event handlers in Node, using just the controls present in this page.
    script = html.split("<script>")[1].split("</script>")[0]
    harness = r"""
const assert = require('node:assert/strict');
const {ids, pairs, fields, methods} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const element = () => ({
  children: [], append(node) {this.children.push(node)}, replaceChildren() {this.children = []},
  setAttribute(k,v) {this[k] = v}
});
const ui = Object.fromEntries(ids.map(id => [id, element()]));
const buttons = Object.fromEntries(pairs.map(pair => [pair, {...element(), dataset:{pair}}]));
const document = {
  getElementById:id => ui[id], createElement:element, createElementNS:element,
  querySelectorAll:() => Object.values(buttons)
};
const keys = Object.keys(methods);
ui.evidence.textContent = JSON.stringify(methods);
ui.inputs.querySelector = () => null;
ui.inputs.querySelectorAll = () => fields.map(([id,v]) => ({id, valueAsNumber:Number(v)}));
ui.choice.value = 'L';
ui.reference.value = 'H';
for (const menu of [ui.choice, ui.reference]) menu.options = keys.map(value => ({value}));
SCRIPT
function check(pair) {
  const [a,b] = pair;
  assert.equal(ui.choice.value + ui.reference.value, pair);
  assert.equal(ui.choice.options.find(o => o.disabled).value, b);
  assert.equal(ui.reference.options.find(o => o.disabled).value, a);
  const rows = ui.rows.children.filter(row => row.onclick);
  assert.equal(rows.findIndex(row => row.disabled), keys.indexOf(b));
  assert.equal(rows.findIndex(row => row['aria-pressed'] === 'true'), keys.indexOf(a));
  const ledger = label => ui.totals.children.find(tr => tr.children[0].textContent === label)
    .children.slice(1).map(el => Number(el.textContent));
  assert.deepEqual(ledger('JEV calls'), [methods[a].calls, methods[b].calls]);
  const humanPerItem = k => Number((estimate(methods[k], {
    reviews:10, fix_rate:0.8, spoil_rate:0.02, review_s:15, correction_s:30, downstream_s:180
  }).human_s / methods[k].review_errors.length).toFixed(2));
  assert.ok(ui.manual.textContent.includes(humanPerItem(a) + ' s for the selected approach'));
  assert.ok(ui.manual.textContent.includes(humanPerItem(b) + ' s for the reference'));
  assert.ok(ui.reviewGain.textContent.includes('reviewing 10 items'));
  assert.deepEqual(ledger('Errors before review'), [methods[a].wrong, methods[b].wrong]);
}
check('LH');
buttons.LE.onclick();
check('LE');
assert.equal(ui.baseline.textContent, 'Always JEV\nTitle + excerpt');
assert.equal(ui.humanDiff.className, 'less');
ui.swap.onclick();
check('EL');
assert.equal(ui.humanDiff.className, 'more');
buttons.RH.onclick();
check('RH');
buttons.LR.onclick();
check('LR');
ui.choice.value = 'H';
ui.choice.onchange();
check('HR');
ui.reference.value = 'C';
ui.reference.onchange();
check('HC');
buttons.LH.onclick();
check('LH');
"""
    subprocess.run([shutil.which("node"), "-e", harness.replace("SCRIPT", script)],
                   input=json.dumps(fixture), text=True, encoding="utf8", check=True, timeout=15)


@pytest.mark.parametrize("key,value", [
    ("review_errors", [1]), ("wrong", 0), ("machine_s", float("nan")),
    ("fit_s", -1), ("calls", 4),
])
def test_inconsistent_data_never_creates_a_report(tmp_path, data, key, value):
    data["methods"]["H"][key] = value
    target = tmp_path / "bad.html"
    with pytest.raises(ValueError):
        calculator.write_calculator(target, data)
    assert not target.exists()


@pytest.mark.skipif(not shutil.which("node"), reason="Node is optional for checking browser arithmetic")
def test_browser_math_matches_all_six_methods_and_break_even(data):
    cases, expected = [], []
    for reviews, fit, perfect in [(0, False, False), (10, False, False), (17, True, True), (105, True, False)]:
        assumptions = dict(PLAN["assumptions"], reviews=reviews)
        if perfect:
            assumptions.update(fix_rate=1, spoil_rate=0, downstream_s=600)
        methods = data["methods"]
        def cost(row):
            caught = sum(row["review_errors"][:reviews])
            return estimate(caught=caught, escaped=row["wrong"] - caught, machine_s=row["machine_s"],
                            fit_s=row["fit_s"] if fit else 0, **assumptions)

        for method in methods.values():
            for reference in methods.values():
                if method is reference:
                    continue
                a, b = cost(method), cost(reference)
                expected.append((a, break_even(a, b), break_even(a, b, serial=True)))
                cases.append([method, reference, dict(assumptions, fit=fit)])
    code = Path(calculator.__file__).with_suffix(".js").read_text(encoding="utf8") + """
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));
console.log(JSON.stringify(cases.map(([first, base, inputs]) => {
  const a = estimate(first, inputs), b = estimate(base, inputs);
  return [a, breakEven(a,b,false), breakEven(a,b,true)];
})));
"""
    run = subprocess.run([shutil.which("node"), "-e", code], input=json.dumps(cases), text=True,
                         capture_output=True, check=True, encoding="utf8", timeout=15)
    for result, reference in zip(json.loads(run.stdout), expected, strict=True):
        assert result[0] == pytest.approx(reference[0])
        assert result[1:] == pytest.approx(reference[1:])
