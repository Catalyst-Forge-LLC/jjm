'use strict';

// Use the desk study's expected labor model, adding retrieval to serial time only.
function estimate(row, input) {
  const {reviews, fix_rate, spoil_rate, review_s, correction_s, downstream_s, fit, fetch_s} = input;
  const caught = row.review_errors.slice(0, reviews).reduce((sum, x) => sum + x, 0);
  const escaped = row.wrong - caught;
  const fixed = caught * fix_rate;
  const introduced = (reviews - caught) * spoil_rate;
  const unrepaired = escaped + (caught - fixed) + introduced;
  const review = reviews * review_s;
  const correction = (fixed + introduced) * correction_s;
  const downstream = unrepaired * downstream_s;
  const human_s = review + correction + downstream;
  const fit_s = fit ? row.fit_s : 0;
  const retrieval_s = row.reads * fetch_s;
  return {reviews, caught, escaped, fixed, introduced, unrepaired, human_s, fit_s, retrieval_s,
    review_s:review, correction_s:correction, downstream_s:downstream, machine_s:row.machine_s,
    reads:row.reads, calls:row.calls, wrong:row.wrong, serial_s:human_s + row.machine_s + fit_s + retrieval_s};
}

// Compare straight lines at a common per-unit cost. A zero crossing is meaningful.
function breakEven(a, b, fetch) {
  const base = m => fetch ? m.human_s + m.machine_s + m.fit_s : m.review_s + m.correction_s;
  const unit = fetch ? 'reads' : 'unrepaired';
  const slope = a[unit] - b[unit];
  if (Math.abs(slope) <= 1e-14 * Math.max(a[unit], b[unit])) return null;
  const seconds = (base(b) - base(a)) / slope;
  return seconds >= 0 ? seconds : null;
}

function start() {
  const $ = id => document.getElementById(id);
  const data = JSON.parse($('evidence').textContent);
  const names = Object.fromEntries(Array.from($('choice').options, o => [o.value, o.textContent]));
  const pairs = document.querySelectorAll('[data-pair]');
  const charges = document.querySelectorAll('[data-fetch]');
  const count = n => n > 0 && n < .05 ? '<0.1' : Number(n.toFixed(1)).toString();
  const seconds = n => n > 0 && n < .01 ? '<0.01 s' : Number(n.toFixed(2)) + ' s';
  const time = n => {
    if (n < 60) return seconds(n);
    const s = Math.round(n), m = Math.floor(s / 60);
    const parts = [];
    if (m >= 60) parts.push(Math.floor(m / 60) + 'h');
    if (m % 60) parts.push(m % 60 + 'm');
    if (s % 60) parts.push(s % 60 + 's');
    return parts.join(' ');
  };

  function add(parent, tag, text = '', cls = '') {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = cls;
    parent.append(node);
    return node;
  }

  const fields = [
    ['Human', 'human_s', time], ['Serial', 'serial_s', time], ['Errors left', 'unrepaired', count],
    ['Reads', 'reads', count], ['JEV calls', 'calls', count],
  ];
  const heading = add($('rows'), 'div', '', 'columns headers');
  add(heading, 'h3', 'Approach');
  for (const [label] of fields) add(heading, 'span', label);
  const rows = {};
  for (const [key, name] of Object.entries(names)) {
    const button = add($('rows'), 'button', '', 'columns method');
    button.type = 'button';
    button.onclick = () => choose(key, $('reference').value);
    const marker = add(add(button, 'span', name, 'name'), 'small', 'Reference');
    const values = fields.map(([label]) => {
      const cell = add(button, 'span', '', 'value');
      add(cell, 'span', label, 'mobile');
      return add(cell, 'b');
    });
    const chart = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    chart.setAttribute('viewBox', '0 0 100 10');
    chart.setAttribute('preserveAspectRatio', 'none');
    chart.setAttribute('aria-hidden', 'true');
    button.append(chart);
    const bars = Array.from({length:3}, () => {
      const rect = document.createElementNS(chart.namespaceURI, 'rect');
      rect.setAttribute('height', 10);
      chart.append(rect);
      return rect;
    });
    rows[key] = {button, marker, values, bars};
  }

  function chart(results, k, ref) {
    const scale = Math.max(...Object.values(results).map(m => m.serial_s));
    for (const [key, m] of Object.entries(results)) {
      const {button, marker, values, bars} = rows[key];
      button.disabled = key === ref;
      marker.hidden = key !== ref;
      button.setAttribute('aria-pressed', String(key === k));
      const description = fields.map(([label, field, fmt], i) => {
        const text = fmt(m[field]);
        values[i].textContent = text;
        return label + ' ' + text;
      });
      button.setAttribute('aria-label', names[key] + (key === ref ? ' reference' : '') + '. ' + description.join(', '));
      let start = 0;
      [m.machine_s + m.fit_s, m.retrieval_s, m.human_s].forEach((s, i) => {
        const width = 100 * s / scale;
        bars[i].setAttribute('x', start);
        bars[i].setAttribute('width', width);
        start += width;
      });
    }
  }

  function metric(id, a, b, fmt) {
    $(id).textContent = fmt(a);
    const diff = $(id + 'Diff');
    const d = a - b;
    const tied = Math.abs(d) < 1e-9;
    diff.textContent = tied ? 'Same as reference' :
      fmt(Math.abs(d)) + (d > 0 ? ' more' : id === 'residual' ? ' fewer' : ' less');
    diff.className = tied ? '' : d > 0 ? 'more' : 'less';
  }

  function ledger(k, ref, a, b) {
    $('selected').textContent = names[k];
    $('baseline').textContent = names[ref];
    $('totals').replaceChildren();
    for (const [label, key, fmt, total] of [
      ['Article bodies opened', 'reads', count], ['JEV calls', 'calls', count],
      ['Errors before review', 'wrong', count], ['Errors in queue', 'caught', count],
      ['Outside queue', 'escaped', count], ['Expected fixes', 'fixed', count],
      ['New mistakes', 'introduced', count], ['Errors after review', 'unrepaired', count, true],
      ['Inspection', 'review_s', time], ['Changes', 'correction_s', time],
      ['Later repairs', 'downstream_s', time], ['Active human time', 'human_s', time, true],
      ['Machine time', 'machine_s', time], ['Training charged', 'fit_s', time],
      ['Added retrieval', 'retrieval_s', time], ['Serial completion', 'serial_s', time, true],
    ]) {
      const tr = add($('totals'), 'tr', '', total ? 'total' : '');
      add(tr, 'th', label).scope = 'row';
      for (const row of [a, b]) add(tr, 'td', fmt(row[key]));
    }
    const x = breakEven(a, b, true);
    const fewer = names[a.reads < b.reads ? k : ref];
    $('fetchPoint').textContent = a.reads === b.reads ?
      'Both open the same number of articles. Fetch time cannot change their time difference.' :
      x === null ? fewer + ' opens fewer articles and finishes sooner even with free retrieval.' :
      'Serial time is equal at about ' + seconds(x) + ' per article opened. Above that, ' + fewer + ' finishes sooner.';
    const y = breakEven(a, b, false);
    $('repairPoint').textContent = y !== null ? 'Human time is equal at about ' + seconds(y) + ' per later repair.' :
      Math.abs(a.human_s - b.human_s) < 1e-9 ? 'Both require the same work at any repair cost.' :
      names[a.human_s < b.human_s ? k : ref] + ' requires less human work for all nonnegative repair times.';
    const change = a.human_s - a.wrong * input.downstream_s;
    $('reviewGain').textContent = !a.reviews ? 'No articles are queued for review.' :
      Math.abs(change) < 1e-9 ? 'Review leaves estimated human time unchanged.' :
      'For the selected approach, reviewing ' + a.reviews + (a.reviews === 1 ? ' article' : ' articles') +
      (change < 0 ? ' saves ' : ' adds ') + time(Math.abs(change)) +
      ' of human work compared with skipping review and repairing all mistakes later.';
  }

  let input;
  function render() {
    const invalid = $('inputs').querySelector('input:invalid');
    $('problem').hidden = !invalid;
    if (invalid) {
      $('problem').textContent = 'Enter ' + (invalid.step === 'any' ? 'a number' : 'a whole number') +
        ' from ' + invalid.min + ' to ' + invalid.max + '. Results use the last valid settings.';
      if (!input) return;
    } else {
      input = {fit:$('fit').checked};
      for (const field of $('inputs').querySelectorAll('input[type=number]')) {
        input[field.id] = field.valueAsNumber / (field.id.endsWith('_rate') ? 100 : 1);
      }
      $('budget').value = input.reviews;
      $('repair').value = input.downstream_s;
    }
    for (const button of charges) button.setAttribute('aria-pressed', String(+button.dataset.fetch === input.fetch_s));
    const k = $('choice').value, ref = $('reference').value;
    const results = Object.fromEntries(Object.keys(names).map(code => [code, estimate(data[code], input)]));
    const a = results[k], b = results[ref];
    metric('human', a.human_s, b.human_s, time);
    metric('serial', a.serial_s, b.serial_s, time);
    metric('residual', a.unrepaired, b.unrepaired, count);
    $('summaryNote').textContent = input.reviews + ' reviewed per approach · ' + a.reads + ' vs ' + b.reads +
      ' bodies opened · ' + a.calls + ' vs ' + b.calls + ' JEV calls';
    chart(results, k, ref);
    ledger(k, ref, a, b);
  }

  function choose(k, ref) {
    for (const option of $('choice').options) option.disabled = option.value === ref;
    for (const option of $('reference').options) option.disabled = option.value === k;
    $('choice').value = k;
    $('reference').value = ref;
    for (const button of pairs) button.setAttribute('aria-pressed', String(button.dataset.pair === k + ref));
    render();
  }

  $('inputs').oninput = e => {
    if (e.target === $('budget')) $('reviews').value = e.target.value;
    if (e.target === $('repair')) $('downstream_s').value = e.target.value;
    render();
  };
  const updatePair = () => choose($('choice').value, $('reference').value);
  $('choice').onchange = $('reference').onchange = updatePair;
  $('swap').onclick = () => choose($('reference').value, $('choice').value);
  for (const button of pairs) button.onclick = () => choose(...button.dataset.pair);
  for (const button of charges) button.onclick = () => { $('fetch_s').value = button.dataset.fetch; render(); };
  $('inputs').onsubmit = e => e.preventDefault();
  $('restore').onclick = () => { $('inputs').reset(); render(); };
  $('none').onclick = () => { $('reviews').value = 0; render(); };
  $('all').onclick = () => { $('reviews').value = $('budget').max; render(); };
  $('perfect').onclick = () => { $('fix_rate').value = 100; $('spoil_rate').value = 0; render(); };
  updatePair();
  $('app').hidden = false;
}

if (typeof document !== 'undefined') start();
