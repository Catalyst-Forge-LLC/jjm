"use strict";

const strategies = {
  base:"Use the usual router and review queue.",
  immediate:"Ask when a rule is drafted. The simulated reviewer always approves.",
  wait:"Keep the draft silent until its first later match. Approval comes before deciding that case.",
  case:"Show a past example on each match. Add a check only outside the usual queue. No rule is activated.",
  random:"Spend the same extra checks on random cases outside the usual queue.",
  gap:"Spend the same extra checks on the next closest original scores.",
  selective:"Wait for a match. Approve only if the evidence still qualifies and the proposed section ranks second. Never resubmit."
};
const labor = {reviews:"Checks", edits:"Changes", residual:"Later repairs", proposals:"Proposal inspections",
               retired:"Retirement inspections", reading:"Past examples read"};

function cumulative(blocks, rates, code) {
  const totals = {n:0, correct:0, after:0, reviews:0, edits:0, residual:0, proposals:0, retired:0,
                  machine_s:0, extra:0, asks:0, declines:0, cards:0};
  return blocks.map(block => {
    for (const key of Object.keys(totals)) totals[key] += block[key];
    // Extra checks already contribute to reviews and declines to proposals.
    const counts = {...totals, reading:code === "case" ? totals.cards : 0};
    const seconds = Object.keys(labor).reduce((s, k) => s + counts[k] * rates[k], 0);
    // Remove accumulated floating-point noise before formatting minutes.
    const human = Math.round(seconds * 1e6) / 1e6 / 60;
    const delay = totals.asks * rates.asks / 60;
    const machine = totals.machine_s / 60;
    return {...counts, active:block.active, human, machine, delay, serial:human + machine + delay,
      raw:100 * totals.correct / totals.n, post:100 * totals.after / totals.n};
  });
}

/* include timeline.js */

function show() {
  const streams = JSON.parse(byId("evidence").textContent);
  const stream = byId("model"), choice = byId("choice"), reference = byId("reference");
  const form = byId("inputs"), slider = byId("block");
  const pairs = document.querySelectorAll("[data-pair]");
  const delays = document.querySelectorAll("[data-delay]");
  const charges = {...labor, asks:"Mid-block delays"};

  function update() {
    const current = streams[stream.value], paths = current.paths;
    const name = paths[choice.value].name, ref = paths[reference.value].name;
    for (const pair of pairs) pair.setAttribute("aria-pressed", pair.dataset.pair === choice.value + " " + reference.value);
    for (const button of delays) button.setAttribute("aria-pressed", Number(button.dataset.delay) === byId("asks").valueAsNumber);
    const pos = slider.valueAsNumber, index = pos - 1;
    byId("prev").disabled = pos === 1;
    byId("next").disabled = pos === Number(slider.max);
    text("period", "Through block " + pos + " of " + slider.max);
    const invalid = !form.checkValidity();
    byId("problem").hidden = !invalid;
    for (const id of ["metrics", "summaryNote", "compare", "ledger"]) byId(id).hidden = invalid;
    if (invalid) return;
    const rates = Object.fromEntries(Object.keys(charges).map(k => [k, byId(k).valueAsNumber]));
    const history = {};
    for (const [code, path] of Object.entries(paths)) history[code] = cumulative(path.blocks, rates, code);
    const a = history[choice.value][index], b = history[reference.value][index];
    const period = "Through block " + pos + " of " + slider.max + " · " + fmt(a.n) + " headlines";
    text("period", period);
    for (const k of ["raw", "post", "human", "serial"]) {
      const delta = a[k] - b[k];
      text(k, fmt(a[k]) + (accuracy(k) ? "%" : " min"));
      text(k + "Diff", signed(delta) + unit(k));
      byId(k + "Diff").className = shade(delta, k);
    }
    text("summaryNote", name + " minus " + ref + " in percentage points or minutes. Proposal inspections "
      + fmt(a.proposals) + " vs " + fmt(b.proposals) + " · Mid-block requests " + fmt(a.asks) + " vs "
      + fmt(b.asks) + " · Extra checks " + fmt(a.extra) + " vs " + fmt(b.extra) + ".");
    trend(history[choice.value], history[reference.value], name, ref, index);
    text("through", current.name + " · " + period);
    byId("rows").replaceChildren();
    for (const [code, series] of Object.entries(history)) {
      const r = series[index], chosen = code === choice.value, baseline = code === reference.value;
      const role = chosen && baseline ? "Both" : chosen ? "Selected" : baseline ? "Reference" : "";
      row("rows", paths[code].name + (role ? " · " + role : ""),
          [r.human, r.machine, r.delay, r.serial, r.raw, r.post].map(fmt), chosen ? "picked" : baseline ? "total" : "");
    }
    text("nameA", name);
    text("nameB", ref);
    byId("work").replaceChildren();
    for (const [key, label] of Object.entries(charges)) {
      row("work", label, [a, b].map(r => fmt(r[key]) + " · " + fmt(r[key] * rates[key] / 60) + " min"));
    }
    row("work", "Extra checks included", [fmt(a.extra), fmt(b.extra)]);
    row("work", "Declines included", [fmt(a.declines), fmt(b.declines)]);
    row("work", "Rules at block start", [fmt(a.active), fmt(b.active)]);
  }

  function changeStream() {
    const current = streams[stream.value], paths = current.paths;
    const last = paths.base.blocks.length;
    const atEnd = slider.valueAsNumber === Number(slider.max);
    slider.max = String(last);
    slider.valueAsNumber = atEnd ? last : Math.min(slider.valueAsNumber, last);
    text("last", "Block " + last);
    const note = stream.value === "june" ? "The primary retrospective test." : "A replay of the previous study’s cases.";
    text("streamInfo", current.name + " · " + fmt(current.n) + " headlines in blocks of up to 50. " + note);
    for (const menu of [choice, reference]) {
      for (const option of menu.options) option.textContent = paths[option.value].name;
    }
    byId("strategies").replaceChildren();
    for (const [code, description] of Object.entries(strategies)) {
      byId("strategies").append(node("dt", paths[code].name), node("dd", description));
    }
    update();
  }
  for (const pair of pairs) pair.onclick = () => {
    [choice.value, reference.value] = pair.dataset.pair.split(" ");
    update();
  };
  for (const button of delays) button.onclick = () => {
    byId("asks").valueAsNumber = Number(button.dataset.delay);
    update();
  };
  form.onsubmit = event => event.preventDefault();
  stream.onchange = changeStream;
  form.oninput = choice.onchange = reference.onchange = byId("measure").onchange = slider.oninput = update;
  byId("restore").onclick = () => { form.reset(); update(); };
  byId("prev").onclick = () => { slider.stepDown(); update(); };
  byId("next").onclick = () => { slider.stepUp(); update(); };
  changeStream();
  byId("app").hidden = false;
}
if (typeof document !== "undefined") show();
