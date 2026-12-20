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
    assert 'value="L" selected' in html
    for tag in ("style", "script"):
        content = re.search(f"<{tag}>(.*?)</{tag}>", html, re.S).group(1)
        digest = base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()
        assert "'sha256-" + digest + "'" in html
    with pytest.raises(FileExistsError):
        calculator.write_calculator(out, data)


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
        for method in methods.values():
            def cost(row):
                caught = sum(row["review_errors"][:reviews])
                return estimate(caught=caught, escaped=row["wrong"] - caught, machine_s=row["machine_s"],
                                fit_s=row["fit_s"] if fit else 0, **assumptions)

            a, b = cost(method), cost(methods["H"])
            expected.append((a, break_even(a, b), break_even(a, b, serial=True)))
            cases.append([method, methods["H"], dict(assumptions, fit=fit)])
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
