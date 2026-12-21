"""Synthetic proposals only. The download harness uses no browser, network or live data."""
import base64
import hashlib
import json
import re
import shutil
import subprocess

import pytest

from trials.rules_review import write_review


@pytest.fixture
def packet():
    return dict(study="a5"*32, rules=[
        dict(id=f"R{i:02d}", proposal=f"If cue {i} appears, choose <Local> & city.",
             discovery=dict(n=12, fixes=7, losses=3), validation=dict(n=6, fixes=1, losses=2),
             examples=[dict(title='City </li><script>bad()</script>', choice="Local", tag="Sports", period="Validation"),
                       dict(title="Election result", choice="Sports", tag="Sports", period="Discovery")],
             test="unseen results", decision="approve") for i in range(1, 5)])


def test_review_shows_original_matches_and_misses_and_no_automatic_decisions(tmp_path, packet):
    out = tmp_path / "draft.html"
    assert write_review(out, packet) == out
    html = out.read_text(encoding="utf8")
    assert packet["study"] in html and "unseen results" not in html
    assert "&lt;Local&gt; &amp; city" in html and "&lt;/li&gt;&lt;script&gt;" in html
    assert "Discovery</th><td>12</td><td>7</td><td>3</td>" in html and "<strong>+4</strong>" in html
    assert "Validation</th><td>6</td><td>1</td><td>2</td>" in html and "<strong>-1</strong>" in html
    assert "Original match" in html and "Original miss" in html and "Election result" in html
    assert "English Wikinews contributors via MegaRhyme" in html and "CC BY 2.5" in html
    assert "Nothing here activates a rule" in html
    assert re.findall(r'value="(\w+)" checked', html) == ["pending"] * 4
    assert html.count('maxlength="500"') == 4
    for n in range(1, 5):
        assert re.findall(f'name="decision-{n}" value="(\\w+)"', html) == ["pending", "approve", "reject", "defer"]
    assert "default-src 'none'" in html and "form-action 'none'" in html
    for forbidden in ('src="', 'href="http', 'localStorage', 'sessionStorage', 'fetch(', 'innerHTML'):
        assert forbidden not in html
    for tag in ("script", "style"):
        assert html.count(f"<{tag}>") == 1
        text = html.split(f"<{tag}>")[1].split(f"</{tag}>")[0]
        digest = base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()
        assert f"{tag}-src 'sha256-{digest}'" in html
    with pytest.raises(FileExistsError):
        write_review(out, packet)


def test_optional_word_lists_and_rule_conditions_stay_readable_and_escaped(tmp_path, packet):
    packet.update(model="Classifier <A>", vocabulary={"First & second": ["zebra", "apple", "A&B"], "Other": []})
    first, second = packet["rules"][0]["examples"]
    first.update(lead="Short <lead> & </p>", runner="Local & city", gap=.049999,
                 cues=["zebra", "</strong><script>"])
    second.update(gap=0.0, cues=[])
    html = write_review(tmp_path / "with-evidence.html", packet).read_text(encoding="utf8")
    assert "Original classifier <strong>Classifier &lt;A&gt;" in html
    assert "Title and lead count once together" in html and "at least 70%" in html
    assert "<details><summary>First &amp; second (3)</summary>" in html
    assert "<ol><li>zebra</li><li>apple</li><li>A&amp;B</li></ol>" in html
    assert "Other (0)" in html and "No words qualified." in html
    assert "Short &lt;lead&gt; &amp; &lt;/p&gt;" in html and "Runner-up <strong>Local &amp; city" in html
    assert "Top two score gap <strong>0.049999" in html and "Top two score gap <strong>0.0" in html
    assert "Matched words <strong>zebra, &lt;/strong&gt;&lt;script&gt;" in html
    assert "Matched words <strong>None" in html and html.count('<p class="lead">') == 1
    assert html.count("<script>") == 1


@pytest.mark.parametrize("bad", ["study", "duplicate", "counts", "negative", "boolean", "blank", "gap", "cues"])
def test_bad_packets_do_not_create_files(tmp_path, packet, bad):
    first = packet["rules"][0]
    if bad == "study":
        packet["study"] = "<invalid>"
    elif bad == "duplicate":
        first["id"] = "R02"
    elif bad == "counts":
        first["discovery"]["n"] = 9
    elif bad == "negative":
        first["discovery"]["losses"] = -1
    elif bad == "boolean":
        first["validation"]["fixes"] = True
    elif bad == "gap":
        first["examples"][0]["gap"] = float("nan")
    elif bad == "cues":
        first["examples"][0]["cues"] = "not an array"
    else:
        first["proposal"] = " "
    out = tmp_path / "invalid.html"
    with pytest.raises(ValueError):
        write_review(out, packet)
    assert not out.exists()


def test_empty_packet_and_no_examples(tmp_path, packet):
    packet["rules"][0]["examples"] = []
    assert "No example headlines" in write_review(tmp_path / "no-examples.html", packet).read_text(encoding="utf8")
    packet["rules"] = []
    html = write_review(tmp_path / "empty.html", packet).read_text(encoding="utf8")
    assert "No proposals in this packet" in html and "0 pending" in html
    assert 'type="radio"' not in html and "Download decisions.json" in html


@pytest.mark.skipif(not shutil.which("node"), reason="Node needed for local download test")
@pytest.mark.parametrize("n", [0, 4])
def test_download_exact_draft_and_changes_without_a_browser(tmp_path, packet, n):
    packet.update(model="Sample", vocabulary={"Local": ["town"]})
    packet["rules"][0]["examples"][0].update(gap=.25, runner="Other", lead="Town news.", cues=["town"])
    packet["rules"] = packet["rules"][:n]
    html = write_review(tmp_path / "draft.html", packet).read_text(encoding="utf8")
    script = html.split("<script>")[1].split("</script>")[0]
    page = dict(ids=re.findall(r' id="([^"]+)"', html), keys=re.findall(r'<span class="code">([^<]+)', html),
                digest=re.search(r'<code id="study">([^<]+)', html)[1])
    harness = """
const assert = require("node:assert/strict");
const {ids, keys, digest} = JSON.parse(require("fs").readFileSync(0, "utf8"));
const ui = Object.fromEntries(ids.map(id => [id, {}]));
const fields = keys.map(key => ({".code": {textContent:key}, "input:checked": {value:"pending"},
                                "textarea": {value:""}}));
const rows = fields.map((data, i) => ({id:"proposal-"+(i+1), querySelector:key => data[key]}));
ui.proposals.reset = () => {};
ui.proposals.querySelectorAll = key => key === "article[id]" ? rows : [];
ui.study.textContent = digest;
const files = [];
const document = {
  getElementById: key => ui[key], body:{append(){}},
  createElement: tag => ({remove(){}, click(){assert.equal(this.download, "decisions.json"); files.push(this.href)}})
};
const URL = {createObjectURL: blob => blob, revokeObjectURL(){}};
const setTimeout = fn => fn();
const Blob = class {
  constructor(parts, options) {assert.equal(options.type, "application/json"); return JSON.parse(parts.join(""))}
};
SCRIPT
assert.equal(ui.download.disabled, false);
ui.download.onclick();
assert.equal(ui.next.hidden, !keys.length);
fields.forEach((row, i) => {
  row["input:checked"].value = ["approve", "reject", "defer", "pending"][i];
  row.textarea.value = i === 0 ? 'Line 1\\n"Quote" & </script>' : i === 1 ? 'x'.repeat(500) : "";
});
ui.proposals.onchange();
if (keys.length) {
  assert.equal(ui.next.href, "#proposal-4");
  assert.match(ui.counts.textContent, /1 pending .*1 approved .*1 rejected .*1 deferred/);
}
ui.download.onclick();
console.log(JSON.stringify(files));
"""
    result = subprocess.run([shutil.which("node"), "-e", harness.replace("SCRIPT", script)],
                            text=True, encoding="utf8", capture_output=True, check=True,
                            input=json.dumps(page), timeout=10)
    before, after = json.loads(result.stdout)
    ids = [r["id"] for r in packet["rules"]]
    assert before == dict(study=packet["study"], decisions=[dict(id=k, decision="pending", note="") for k in ids])
    actions = ["approve", "reject", "defer", "pending"]
    notes = ['Line 1\n"Quote" & </script>', 'x'*500, "", ""]
    assert after == dict(study=packet["study"], decisions=[
        dict(id=k, decision=actions[i], note=notes[i]) for i, k in enumerate(ids)])
