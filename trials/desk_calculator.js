'use strict';

// The browser uses the same units and review assumptions as trials.desk_cost.
function estimate(row, input) {
  const {reviews, fix_rate, spoil_rate, review_s, correction_s, downstream_s, fit} = input;
  const caught = row.review_errors.slice(0, reviews).reduce((sum, n) => sum + n, 0);
  const escaped = row.wrong - caught;
  const fixed = caught * fix_rate;
  const introduced = (reviews - caught) * spoil_rate;
  const unrepaired = escaped + (caught - fixed) + introduced;
  const review = reviews * review_s;
  const correction = (fixed + introduced) * correction_s;
  const downstream = unrepaired * downstream_s;
  const human_s = review + correction + downstream;
  const fit_s = fit ? row.fit_s : 0;
  return {reviews, caught, escaped, fixed, introduced, unrepaired, human_s, fit_s,
    review_s: review, correction_s: correction, downstream_s: downstream,
    machine_s: row.machine_s, serial_s: human_s + row.machine_s + fit_s};
}

function breakEven(a, b, serial) {
  const base = m => m.review_s + m.correction_s + (serial ? m.machine_s + m.fit_s : 0);
  const slope = a.unrepaired - b.unrepaired;
  if (Math.abs(slope) <= 1e-14 * Math.max(a.unrepaired, b.unrepaired)) return null;
  const seconds = (base(b) - base(a)) / slope;
  return seconds >= 0 ? seconds : null;
}

function start() {
  const $ = id => document.getElementById(id);
  const data = JSON.parse($('evidence').textContent);
  const names = {S:'Small model', H:'Always JEV', R:'JJM at 0.70',
                 C:'Small model', E:'Always JEV', L:'JJM at 0.70'};
  const title = k => 'SHR'.includes(k) ? 'Title only' : 'Title + excerpt';
  const labels = ['Human time', 'Serial time', 'Errors left', 'JEV calls'];
  const time = seconds => {
    if (seconds === 0) return '0 s';
    if (seconds < 1) return '<1 s';
    const s = Math.round(seconds);
    if (s < 60) return s + ' s';
    if (s < 3600) return Math.floor(s / 60) + 'm' + (s % 60 ? ' ' + s % 60 + 's' : '');
    const m = Math.round(s / 60);
    return Math.floor(m / 60) + 'h' + (m % 60 ? ' ' + m % 60 + 'm' : '');
  };
  const count = n => n > 0 && n < .05 ? '<0.1' : Number(n.toFixed(1)).toString();
  const seconds = n => n > 0 && n < .01 ? '<0.01 s' : Number(n.toFixed(2)) + ' s';
  const machine = s => s < 60 ? seconds(s) : time(s);
  const add = (parent, tag, text, cls) => {
    const el = document.createElement(tag);
    if (text) el.textContent = text;
    if (cls) el.className = cls;
    parent.append(el);
    return el;
  };
  const display = {};
  for (const group of ['SHR', 'CEL']) {
    const heading = add($('rows'), 'div', '', 'columns headers');
    add(heading, 'h3', title(group[0]));
    for (const label of labels) add(heading, 'span', label);
    for (const k of group) {
      const row = add($('rows'), 'button', '', 'columns method');
      const name = add(row, 'span', names[k], 'name');
      const marker = add(name, 'small', 'Reference');
      row.type = 'button';
      row.onclick = () => choose(k, $('reference').value);
      const values = labels.map(label => {
        const cell = add(row, 'span', '', 'value');
        add(cell, 'span', label, 'mobile');
        return add(cell, 'b');
      });
      const chart = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      chart.setAttribute('viewBox', '0 0 100 10');
      chart.setAttribute('preserveAspectRatio', 'none');
      chart.setAttribute('aria-hidden', 'true');
      row.append(chart);
      const bars = ['review_s', 'correction_s', 'downstream_s'].map(field => {
        const bar = document.createElementNS(chart.namespaceURI, 'rect');
        bar.setAttribute('height', '10');
        chart.append(bar);
        return {field, bar};
      });
      display[k] = {row, marker, values, bars};
    }
  }

  function metric(id, key, a, b, fmt) {
    const delta = a[key] - b[key], size = Math.abs(delta);
    $(id).textContent = fmt(a[key]);
    const diff = $(id + 'Diff');
    diff.textContent = size < 1e-9 ? 'Same as reference' :
      fmt(size) + (delta > 0 ? ' more' : id === 'left' ? ' fewer' : ' less');
    diff.className = size < 1e-9 ? '' : delta > 0 ? 'more' : 'less';
  }

  function ledger(k, ref, a, b) {
    $('selected').textContent = names[k] + '\n' + title(k);
    $('baseline').textContent = names[ref] + '\n' + title(ref);
    $('totals').replaceChildren();
    const calls = add($('totals'), 'tr');
    add(calls, 'th', 'JEV calls').scope = 'row';
    for (const code of [k, ref]) add(calls, 'td', String(data[code].calls));
    for (const [label, key, fmt, total] of [
      ['Errors before review', 'wrong', count], ['Errors in queue', 'caught', count],
      ['Outside queue', 'escaped', count], ['Expected fixes', 'fixed', count],
      ['New mistakes', 'introduced', count], ['Errors after review', 'unrepaired', count, true],
      ['Inspection', 'review_s', time], ['Changes', 'correction_s', time],
      ['Later repairs', 'downstream_s', time], ['Active human time', 'human_s', time, true],
      ['Machine time', 'machine_s', machine], ['Training charged', 'fit_s', machine],
      ['Serial completion', 'serial_s', time, true],
    ]) {
      const tr = add($('totals'), 'tr', '', total ? 'total' : '');
      add(tr, 'th', label).scope = 'row';
      for (const m of [a,b]) add(tr, 'td', fmt(key === 'wrong' ? m.caught + m.escaped : m[key]));
    }
    const crossing = (label, serial) => {
      const x = breakEven(a, b, serial);
      if (x !== null) return label + ' is equal at ' + seconds(x) + ' per later repair.';
      const key = serial ? 'serial_s' : 'human_s';
      if (Math.abs(a[key] - b[key]) < 1e-9) return label + ' stays equal at every repair cost.';
      return label + ' stays lower for ' + (a[key] < b[key] ? 'the selected approach.' : 'the reference.');
    };
    $('crossing').textContent = crossing('Human time', false) + ' ' + crossing('Serial time', true);
    const n = data[k].review_errors.length;
    $('manual').textContent = 'Estimated human work per article is ' + seconds(a.human_s / n) +
      ' for the selected approach and ' + seconds(b.human_s / n) + ' for the reference. ' +
      'An approach saves labor if sorting by hand, including corrections, takes longer at the same quality.';
    const without = data[k].wrong * input.downstream_s;
    const delta = without - a.human_s;
    $('reviewGain').textContent = !input.reviews ? 'No items are queued for review.' :
      Math.abs(delta) < 1e-9 ? 'Review leaves estimated human time unchanged.' :
      'For the selected approach, reviewing ' + input.reviews + (input.reviews === 1 ? ' item' : ' items') +
      (delta > 0 ? ' saves ' : ' adds ') + time(Math.abs(delta)) +
      ' of human work compared with skipping review and paying for later repairs.';
  }

  const presets = document.querySelectorAll('[data-pair]');
  function choose(k, ref) {
    for (const option of $('choice').options) option.disabled = option.value === ref;
    for (const option of $('reference').options) option.disabled = option.value === k;
    $('choice').value = k;
    $('reference').value = ref;
    for (const button of presets) button.setAttribute('aria-pressed', String(button.dataset.pair === k + ref));
    render();
  }

  let input;
  function render() {
    const invalid = $('inputs').querySelector('input:invalid');
    $('problem').hidden = !invalid;
    if (invalid) {
      $('problem').textContent = 'Enter a whole number from ' + invalid.min + ' to ' + invalid.max +
        '. Results still show your last valid settings.';
      if (!input) return;
    } else {
      input = {fit:$('fit').checked};
      for (const field of $('inputs').querySelectorAll('input[type=number]')) {
        input[field.id] = field.valueAsNumber / (field.id.endsWith('_rate') ? 100 : 1);
      }
      $('budget').value = input.reviews;
      $('repair').value = input.downstream_s;
    }
    const k = $('choice').value, ref = $('reference').value;
    const results = {};
    for (const code of Object.keys(names)) results[code] = estimate(data[code], input);
    const a = results[k], b = results[ref];
    metric('human', 'human_s', a, b, time);
    metric('serial', 'serial_s', a, b, time);
    metric('left', 'unrepaired', a, b, count);
    $('summaryNote').textContent = input.reviews + ' reviewed per approach · ' +
      a.caught + ' vs ' + b.caught + ' errors in review · ' +
      data[k].calls + ' vs ' + data[ref].calls + ' JEV calls';
    const scale = Math.max(1, ...Object.values(results).map(m => m.human_s));
    for (const [code, m] of Object.entries(results)) {
      const {row, marker, values, bars} = display[code];
      row.disabled = code === ref;
      marker.hidden = code !== ref;
      row.setAttribute('aria-pressed', String(code === k));
      const text = [time(m.human_s), time(m.serial_s), count(m.unrepaired), String(data[code].calls)];
      values.forEach((v, i) => v.textContent = text[i]);
      row.setAttribute('aria-label', title(code) + ', ' + names[code] + (code === ref ? ' reference' : '') +
        '. ' + labels.map((label, i) => label + ' ' + text[i]).join(', '));
      let x = 0;
      for (const {bar, field} of bars) {
        const width = m[field] * 100 / scale;
        bar.setAttribute('x', x);
        bar.setAttribute('width', width);
        x += width;
      }
    }
    ledger(k, ref, a, b);
  }

  $('inputs').oninput = e => {
    if (e.target === $('budget')) $('reviews').value = e.target.value;
    if (e.target === $('repair')) $('downstream_s').value = e.target.value;
    render();
  };
  const updatePair = () => choose($('choice').value, $('reference').value);
  $('choice').onchange = $('reference').onchange = updatePair;
  $('swap').onclick = () => choose($('reference').value, $('choice').value);
  for (const button of presets) button.onclick = () => choose(...button.dataset.pair);
  $('inputs').onsubmit = e => e.preventDefault();
  $('restore').onclick = () => { $('inputs').reset(); render(); };
  $('none').onclick = () => { $('reviews').value = 0; render(); };
  $('all').onclick = () => { $('reviews').value = $('budget').max; render(); };
  $('perfect').onclick = () => { $('fix_rate').value = 100; $('spoil_rate').value = 0; render(); };
  updatePair();
  $('app').hidden = false;
}

if (typeof document !== 'undefined') start();
