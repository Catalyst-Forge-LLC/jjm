"""Synthetic arithmetic and interaction checks only. No decision records or browser."""
import base64
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

from trials import rules_calculator as calculator
from trials.desk_cost import estimate
from trials.desk_data import PLAN
from trials.rules_work import economics


@pytest.fixture
def sample():
    def model(name, fee, proposals):
        def row(*misses):
            return dict(machine_s=fee + len(misses), flags=[int(i in misses) for i in range(10)])
        return dict(name=name, proposals=proposals, screened=1, setup_s=20, history_s=55,
                    paths=dict(base=row(0, 4, 7), all=row(4, 5, 7, 8),
                               screen=row(0, 4), alert=row(0, 1, 4)))
    jev = model("AutoTrust JEV", 30, 4)
    jev["balanced"] = 2
    jev["paths"]["balance"] = dict(machine_s=31.2, flags=[1] + [0]*9)
    return dict(n=10, budget=2, models=dict(jev=jev, cpu=model("Small", .25, 6)))


def test_public_numbers_only_offline_and_exclusive(tmp_path, sample):
    path = tmp_path / "calc.html"
    sample["models"]["cpu"].update(name="</script><b>", cases="private content")
    sample["models"]["jev"]["paths"]["screen"]["note"] = "private content"
    assert calculator.write_calculator(path, sample) == path
    html = path.read_text(encoding="utf8")
    assert "</script><b>" not in html and "private content" not in html
    assert "default-src 'none'" in html and 'src="' not in html and "innerHTML" not in html
    assert "cannot approve or apply" in html
    assert '<option value="balance">3-to-1 drafts</option>' in html
    assert "Exploratory 3-to-1 drafts" in html
    for tag in ("style", "script"):
        content = html.split(f"<{tag}>")[1].split(f"</{tag}>")[0]
        digest = base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()
        assert f"{tag}-src 'sha256-{digest}'" in html
    with pytest.raises(FileExistsError):
        calculator.write_calculator(path, sample)


def test_optional_alternative_needs_a_matching_count_and_path(tmp_path, sample):
    path = tmp_path / "calc.html"
    model = sample["models"]["jev"]
    for count in [True, 0, 5, 1.5]:
        model["balanced"] = count
        with pytest.raises(ValueError):
            calculator.write_calculator(path, sample)
    del model["balanced"]
    with pytest.raises(ValueError):
        calculator.write_calculator(path, sample)
    del model["paths"]["balance"]
    html = calculator.write_calculator(path, sample).read_text(encoding="utf8")
    assert '<option value="balance">' not in html


@pytest.mark.parametrize("problem", ["time", "number", "screen", "path", "length", "flag", "alert", "budget"])
def test_invalid_inputs_leave_no_output(tmp_path, sample, problem):
    model = sample["models"]["jev"]
    if problem == "time":
        model["setup_s"] = float("inf")
    elif problem == "number":
        model["proposals"] = True
    elif problem == "screen":
        model["screened"] = model["proposals"] + 1
    elif problem == "path":
        del model["paths"]["base"]
    elif problem == "length":
        model["paths"]["all"]["flags"].pop()
    elif problem == "flag":
        model["paths"]["base"]["flags"][0] = 2
    elif problem == "alert":
        model["paths"]["alert"]["flags"][0] = 0
    else:
        sample["budget"] = 11
    path = tmp_path / "calc.html"
    with pytest.raises(ValueError):
        calculator.write_calculator(path, sample)
    assert not path.exists()


def node(code, data):
    if not shutil.which("node"):
        pytest.skip("Node required for script parity")
    script = Path(calculator.__file__).with_suffix(".js").read_text(encoding="utf8")
    result = subprocess.run(["node", "-e", code.replace("SCRIPT", script)], input=json.dumps(data),
                            text=True, encoding="utf8", capture_output=True, timeout=15, check=True)
    return json.loads(result.stdout)


def test_project_matches_cost_and_rule_economics(sample):
    scenarios = []
    expected = []
    for model in sample["models"].values():
        for reviews, batches, seconds, logs, fix, spoil in [
            (2, 1, 60, False, .8, .02), (2, 10, 60, True, .8, .02), (0, 20, 0, False, .5, .8),
            (10, 4, 30, False, 1, 0), (10, 10, 180, True, 0, 1),
        ]:
            rates = dict(PLAN["assumptions"], fix_rate=fix, spoil_rate=spoil)
            settings = dict(reviews=reviews, batches=batches, seconds_per_rule=seconds, existing=logs, **rates)
            scenarios.append(dict(model=model, input=settings))

            def batch(key):
                path = model["paths"][key]
                caught = sum(path["flags"][:reviews])
                return estimate(reviews=reviews, caught=caught, escaped=sum(path["flags"])-caught,
                                machine_s=path["machine_s"], **rates)

            for k in model["paths"]:
                b = batch(k)
                setup = 0 if k == "base" else model["setup_s"] + (0 if logs else model["history_s"])
                ledger = economics(batch("base"), b, model["proposals"] if k != "base" else 0,
                                   batches=batches, seconds_per_rule=seconds, setup_s=setup)
                fields = {field: ledger[field] for field in ("human_break_even", "serial_break_even",
                                                            "human_saved_s", "serial_saved_s")}
                expected.append(dict(caught=b["caught"], escaped=b["escaped"], introduced=b["introduced"],
                                     accuracy=100*(1-b["unrepaired"]/10), machine=batches*b["machine_s"]+setup,
                                     human=ledger["treatment"]["human_s"], serial=ledger["treatment"]["serial_s"],
                                     approval=ledger["approval_s"], **fields))

    actual = node("""
SCRIPT
const scenarios = JSON.parse(require('fs').readFileSync(0, 'utf8'));
require('node:assert/strict').equal(firstCheaper(60.3,60.2,0.3), 4);
console.log(JSON.stringify(scenarios.flatMap(({model,input}) => Object.values(project(model, input)))));
""", scenarios)
    for row, values in zip(actual, expected, strict=True):
        assert {k: row[k] for k in values} == pytest.approx(values)


def test_switch_models_compare_to_own_baseline_and_restore_controls(tmp_path, sample):
    html = calculator.write_calculator(tmp_path / "calc.html", sample).read_text(encoding="utf8")
    data = dict(ids=re.findall(r' id="(\w+)"', html),
                fields=re.findall(r'<input id="(\w+)" type="number"[^>]*value="(\d+)"', html),
                options=re.findall(r'value="(\w+)">([^<]+)</option>', html.split('id="choice">')[1].split("</select>")[0]),
                payload=html.split('id="evidence">')[1].split("</script>")[0])
    states = node("""
const {ids, fields, options, payload} = JSON.parse(require('fs').readFileSync(0,'utf8'));
const el = () => ({children:[],append(node){this.children.push(node)},replaceChildren(){this.children=[]},
                   setAttribute(k,v){this[k]=v}});
const ui = Object.fromEntries(ids.map(id => [id,el()]));
const document = {getElementById:k=>ui[k],createElement:el};
ui.evidence.textContent=payload;
ui.choice.options=options.map(([value,textContent])=>({value,textContent}));
ui.model.value='jev'; ui.choice.value='screen';
ui.inputs.reset=()=>{for (const [id,v] of fields) ui[id].value=v; ui.existing.checked=false};
ui.inputs.reset();
ui.inputs.querySelector=()=>null;
ui.inputs.querySelectorAll=()=>fields.map(([id])=>({id, valueAsNumber:Number(ui[id].value)}));
SCRIPT
const state=()=>[ui.model.value,ui.choice.value,ui.batches.value,ui.serial.textContent,ui.accuracy.textContent];
const result=[state()];
ui.existing.checked=true; ui.inputs.oninput({target:ui.existing}); result.push(state());
const assert = require('node:assert/strict');
assert.equal(ui.choice.value,'screen');
ui.choice.value='balance'; ui.choice.onchange();
assert.match(ui.summaryNote.textContent,/Exploratory/);
assert.match(ui.screenNote.textContent,/2 met the exploratory/);
assert.equal(ui.balanceNote.hidden,false);
assert.equal(ui.selected.textContent,'3-to-1 drafts');
ui.model.value='cpu'; ui.model.onchange(); result.push(state());
assert.equal(ui.choice.value,'screen');
assert(ui.choice.options[3].disabled && ui.balanceNote.hidden && ui.rows.children[4].hidden);
ui.ten.onclick(); ui.rows.children[3].children[0].children[0].onclick(); result.push(state());
ui.budget.value=0; ui.inputs.oninput({target:ui.budget}); result.push(state());
ui.restore.onclick(); result.push(state());
console.log(JSON.stringify(result));
""", data)
    assert states[0] == states[-1]
    assert states[0][3] != states[1][3] and states[0][4] == states[1][4]
    assert states[1][3] != states[2][3]
    assert states[3][:3] == ["cpu", "alert", 10] and states[3][4] != states[4][4]
