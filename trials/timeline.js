const byId = id => document.getElementById(id);
const text = (id, value) => { byId(id).textContent = value; };
const node = (tag, value) => {
  const item = document.createElement(tag);
  item.textContent = value;
  return item;
};
function row(table, label, cells, className = "") {
  const tr = document.createElement("tr"), th = node("th", label);
  tr.className = className;
  if (table === "history" && className) tr.setAttribute("aria-current", "step");
  th.scope = "row";
  tr.append(th, ...cells.map(value => node("td", value)));
  byId(table).append(tr);
}
const number = new Intl.NumberFormat("en-US", {maximumFractionDigits:2});
const fmt = x => x > 0 && x < .005 ? "<0.01" : number.format(x);
const signed = x => {
  if (Math.abs(x) < 1e-9) return "0";
  const sign = x < 0 ? "−" : "+";
  return sign + (Math.abs(x) < .005 ? Math.abs(x).toPrecision(1) : fmt(Math.abs(x)));
};
const accuracy = key => key === "raw" || key === "post";
const unit = key => accuracy(key) ? " pts" : " min";
const shade = (d, key) => Math.abs(d) < 1e-9 ? "" : (d > 0) === accuracy(key) ? "less" : "more";

function trend(a, b, name, ref, index) {
  const key = byId("measure").value;
  const gaps = a.map((item, i) => item[key] - b[i][key]);
  const bound = Math.ceil(100 * Math.max(.01, ...gaps.map(Math.abs))) / 100;
  const plot = byId("trend");
  plot.replaceChildren();
  const rect = (x, y, width, height, kind) => {
    const bar = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    for (const [k, v] of Object.entries({x, y, width, height, class:kind})) bar.setAttribute(k, v);
    plot.append(bar);
  };
  const step = 600 / gaps.length;
  rect(step * index, 0, step, 160, "marker");
  rect(0, 79.5, 600, 1, "zero");
  text("upper", signed(bound));
  text("lower", signed(-bound));
  byId("last").hidden = a.length === 1;
  text("lineA", name);
  text("lineB", ref);
  byId("history").replaceChildren();
  gaps.forEach((d, i) => {
    const h = d * 80 / bound;
    rect((i + .13) * step, 80 - Math.max(h, 0), .74 * step, Math.abs(h), shade(d, key));
    row("history", i + 1, [fmt(a[i].n), fmt(a[i][key]), fmt(b[i][key]), signed(d)], i === index ? "total" : "");
  });
  const direction = accuracy(key) ? "Positive values mean greater accuracy" : "Negative values mean less time";
  const units = accuracy(key) ? "percentage points" : "minutes";
  text("guide", name + " minus " + ref + " in " + units + " through each block. " + direction + ".");
  text("point", "Highlighted block " + (index + 1) + " · " + signed(gaps[index]) + unit(key));
}
