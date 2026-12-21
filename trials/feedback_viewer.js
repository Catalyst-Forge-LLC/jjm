"use strict";

// Row counts are incremental averages. Only the opening stock of active rules is a snapshot.
function cumulative(blocks, rates) {
  const totals = {n:0, correct:0, after:0, reviews:0, edits:0, residual:0, proposals:0, retired:0, machine_s:0};
  return blocks.map(row => {
    for (const key of Object.keys(totals)) totals[key] += row[key];
    const labor = Object.keys(rates).reduce((sum, key) => sum + rates[key] * totals[key], 0);
    return {...totals, active:row.active, raw:100 * totals.correct / totals.n, post:100 * totals.after / totals.n,
      human:labor / 60, machine:totals.machine_s / 60, serial:(labor + totals.machine_s) / 60};
  });
}

const methods = {
  base:"Keep the original title decisions.",
  eager:"Propose a rule after one correction, without waiting for confirmation.",
  checked:"Require repeated support in different blocks and three fixes per known loss.",
  guarded:"Use the same checks and retire a rule at the first observed reversal of its answer.",
  limited:"Use the guarded approach with feedback from checks alone. Later repairs still take time.",
  frozen:"Use the guarded approach until halfway, then keep the rules fixed."
};
const classifiers = {
  cpu:"The primary classifier is the small title model.",
  jev:"JEV is the larger reference model.",
  route:"JJM replays routing at a 0.70 threshold on the small model’s top score."
};
const actions = {reviews:"Checks", edits:"Changes", residual:"Later repairs",
                 proposals:"Proposals", retired:"Retirements"};
/* include timeline.js */

function show() {
  const models = JSON.parse(byId("evidence").textContent);
  const model = byId("model"), selected = byId("choice"), baseline = byId("reference");
  const slider = byId("block"), form = byId("inputs");
  function explain() {
    text("modelNote", classifiers[model.value]);
    const paths = models[model.value].paths;
    for (const menu of [selected, baseline]) {
      for (const option of menu.options) option.textContent = paths[option.value].name;
    }
    byId("strategies").replaceChildren();
    for (const [code, description] of Object.entries(methods)) {
      byId("strategies").append(node("dt", paths[code].name), node("dd", description));
    }
  }
  function update() {
    const current = models[model.value], paths = current.paths;
    const name = paths[selected.value].name, ref = paths[baseline.value].name;
    const pos = slider.valueAsNumber, index = pos - 1;
    const rates = Object.fromEntries(Object.keys(actions).map(k => [k, byId(k).valueAsNumber]));
    const invalid = !form.checkValidity();
    byId("problem").hidden = !invalid;
    for (const id of ["metrics", "summaryNote", "compare", "ledger"]) byId(id).hidden = invalid;
    byId("prev").disabled = pos === 1;
    byId("next").disabled = pos === Number(slider.max);
    text("period", "Through block " + pos + " of " + slider.max);
    if (invalid) return;

    const history = {};
    for (const [code, path] of Object.entries(paths)) history[code] = cumulative(path.blocks, rates);
    const a = history[selected.value][index], b = history[baseline.value][index];
    text("period", "Through block " + pos + " of " + slider.max + " · " + fmt(a.n) + " headlines");
    for (const key of ["raw", "post", "human", "serial"]) {
      const d = a[key] - b[key];
      text(key, fmt(a[key]) + (accuracy(key) ? "%" : " min"));
      text(key + "Diff", signed(d) + unit(key));
      byId(key + "Diff").className = shade(d, key);
    }
    text("summaryNote", "Differences vs " + ref + " in percentage points or minutes. Active rules at the start of block "
      + pos + " averaged " + fmt(a.active) + " for " + name + " and " + fmt(b.active) + " for " + ref + ".");
    trend(history[selected.value], history[baseline.value], name, ref, index);
    text("through", current.name + " · Through block " + pos + " · " + fmt(a.n) + " headlines");
    byId("rows").replaceChildren();
    for (const [code, series] of Object.entries(history)) {
      const r = series[index], chosen = code === selected.value, reference = code === baseline.value;
      const role = chosen && reference ? "Both" : chosen ? "Selected" : reference ? "Reference" : "";
      row("rows", paths[code].name + (role ? " · " + role : ""), [r.human, r.machine, r.serial, r.raw, r.post].map(fmt),
        chosen ? "picked" : reference ? "total" : "");
    }
    text("nameA", name);
    text("nameB", ref);
    byId("work").replaceChildren();
    for (const [key, label] of Object.entries(actions)) {
      row("work", label, [a, b].map(r => fmt(r[key]) + " · " + fmt(r[key] * rates[key] / 60) + " min"));
    }
  }
  form.onsubmit = event => event.preventDefault();
  form.oninput = update;
  model.onchange = () => { explain(); update(); };
  selected.onchange = baseline.onchange = byId("measure").onchange = slider.oninput = update;
  byId("restore").onclick = () => { form.reset(); update(); };
  byId("prev").onclick = () => { slider.stepDown(); update(); };
  byId("next").onclick = () => { slider.stepUp(); update(); };
  explain();
  update();
  byId("app").hidden = false;
}
if (typeof document !== "undefined") show();
