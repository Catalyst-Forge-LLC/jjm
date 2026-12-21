"use strict";
const byId = id => document.getElementById(id);
const form = byId("proposals");
const cards = Array.from(form.querySelectorAll("article[id]"));
const decision = card => card.querySelector("input:checked").value;

function draft() {
  return {
    study: byId("study").textContent,
    decisions: cards.map(card => ({
      id: card.querySelector(".code").textContent,
      decision: decision(card),
      note: card.querySelector("textarea").value,
    })),
  };
}

function update() {
  const totals = {pending: 0, approve: 0, reject: 0, defer: 0};
  for (const card of cards) totals[decision(card)]++;
  byId("counts").textContent = totals.pending + " pending · " + totals.approve + " approved · " +
    totals.reject + " rejected · " + totals.defer + " deferred";
  const first = cards.find(card => decision(card) === "pending");
  byId("next").hidden = !first;
  if (first) byId("next").href = "#" + first.id;
}

function download() {
  const file = new Blob([JSON.stringify(draft(), null, 2) + "\n"], {type: "application/json"});
  const link = document.createElement("a");
  link.download = "decisions.json";
  link.href = URL.createObjectURL(file);
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}

form.reset();
for (const field of form.querySelectorAll("fieldset")) field.disabled = false;
form.onchange = update;
form.onsubmit = event => event.preventDefault();
update();
byId("download").onclick = download;
byId("download").disabled = false;
