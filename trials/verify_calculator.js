'use strict';

// Match trials.verify_work.cost. Priority errors are already included in the base repair cost.
function estimate(row, queue, input) {
  const flags = row.queues[queue];
  const {reviews, fix_rate, spoil_rate} = input;
  let caught = 0, priority_caught = 0, priority_reviews = 0, priority_wrong = 0;
  flags.forEach(([error, priority], rank) => {
    priority_wrong += error * priority;
    if (rank < reviews) {
      caught += error;
      priority_reviews += priority;
      priority_caught += error * priority;
    }
  });
  const escaped = row.wrong - caught;
  const fixed = caught * fix_rate;
  const introduced = (reviews - caught) * spoil_rate;
  const unrepaired = escaped + (caught - fixed) + introduced;
  const priority_escaped = priority_wrong - priority_caught;
  const priority_unrepaired = priority_escaped + priority_caught * (1 - fix_rate) +
    (priority_reviews - priority_caught) * spoil_rate;
  const review_s = reviews * input.review_s;
  const correction_s = (fixed + introduced) * input.correction_s;
  const surcharge_s = priority_unrepaired * input.extra_s;
  const downstream_s = unrepaired * input.downstream_s + surcharge_s;
  const human_s = review_s + correction_s + downstream_s;
  const retrieval_s = row.reads * input.fetch_s;
  return {reviews, caught, escaped, fixed, introduced, unrepaired, priority_unrepaired, priority_wrong,
    priority_caught, priority_reviews, priority_escaped, review_s, correction_s, surcharge_s, downstream_s,
    human_s, retrieval_s, serial_s:human_s + row.machine_s + retrieval_s, accuracy:100*(1-unrepaired/flags.length),
    matches:flags.length-unrepaired, wrong:row.wrong, calls:row.calls, reads:row.reads, machine_s:row.machine_s};
}

function start() {
  const $ = id => document.getElementById(id);
  const methods = JSON.parse($('evidence').textContent);
  const menus = ['choice', 'queue', 'reference', 'refQueue'].map($);
  const queues = Array.from($('queue').options, o => o.value);
  const pairs = document.querySelectorAll('[data-pair]');
  const decimal = n => n > 0 && n < .05 ? '<0.1' : String(Number(n.toFixed(1)));
  const min = s => decimal(s / 60) + ' min';
  const pct = n => decimal(n) + '%';
  const label = (k,q) => methods[k].name + ' · ' + q;
  const add = (parent, tag, text = '') => {
    const el = document.createElement(tag);
    el.textContent = text;
    parent.append(el);
    return el;
  };

  function choose(k, q, ref, rq) {
    [k, q, ref, rq].forEach((value, i) => menus[i].value = value);
    render();
  }

  const cells = [];
  for (const [k, method] of Object.entries(methods)) {
    const tr = add($('rows'), 'tr');
    add(tr, 'th', method.name).scope = 'row';
    for (const q of queues) {
      const button = add(add(tr, 'td'), 'button');
      button.type = 'button';
      button.onclick = () => choose(k, q, $('reference').value, $('refQueue').value);
      const number = add(button, 'span');
      const bar = add(button, 'progress');
      bar.setAttribute('aria-hidden', 'true');
      cells.push({k, q, button, number, bar});
    }
  }

  function matrix(results, k, q, ref, rq) {
    const field = $('measure').value;
    const unit = $('measure').selectedOptions[0].textContent;
    const max = Math.max(...cells.map(c => results[c.k][c.q][field]), 1);
    for (const c of cells) {
      const value = results[c.k][c.q][field];
      const selected = c.k === k && c.q === q;
      const base = c.k === ref && c.q === rq;
      c.number.textContent = decimal(field.endsWith('_s') ? value / 60 : value);
      c.bar.value = value / max;
      c.button.setAttribute('aria-pressed', String(selected));
      c.button.setAttribute('data-ref', String(base));
      c.button.setAttribute('aria-label', label(c.k, c.q) + (base ? ', reference' : '') +
        ', ' + unit + ' ' + c.number.textContent);
    }
  }

  function metric(id, x, y, fmt, higher = false) {
    $(id).textContent = fmt(x);
    const diff = $(id + 'Diff');
    const d = x - y, tied = Math.abs(d) < 1e-9;
    diff.className = tied ? '' : (higher ? d > 0 : d < 0) ? 'less' : 'more';
    diff.textContent = tied ? 'Same as reference' : higher ?
      decimal(Math.abs(d)) + (d > 0 ? ' points higher' : ' points lower') :
      min(Math.abs(d)) + (d > 0 ? ' more' : ' less');
  }

  function ledger(a, b) {
    $('totals').replaceChildren();
    for (const [text, field, fmt = decimal, total] of [
      ['Bodies opened', 'reads'], ['JEV calls', 'calls'], ['Errors before review', 'wrong'],
      ['Errors in review', 'caught'], ['Errors outside review', 'escaped'], ['Expected fixes', 'fixed'],
      ['New mistakes', 'introduced'], ['Errors left', 'unrepaired', decimal, true],
      ['Priority errors left', 'priority_unrepaired'], ['Matches after review', 'matches'],
      ['After-review accuracy', 'accuracy', pct, true],
      ['Inspection', 'review_s', min], ['Editing', 'correction_s', min],
      ['Later repairs', 'downstream_s', min], ['Of which priority surcharge', 'surcharge_s', min],
      ['Human time', 'human_s', min, true], ['Machine estimate', 'machine_s', min],
      ['Added retrieval', 'retrieval_s', min], ['Serial completion', 'serial_s', min, true],
    ]) {
      const tr = add($('totals'), 'tr');
      if (total) tr.className = 'total';
      add(tr, 'th', text).scope = 'row';
      for (const result of [a,b]) add(tr, 'td', fmt(result[field]));
    }
  }

  let input;
  function render() {
    const invalid = $('inputs').querySelector('input:invalid');
    $('problem').hidden = !invalid;
    if (invalid) {
      $('problem').textContent = 'Enter ' + (invalid.step === 'any' ? 'a number' : 'a whole number') +
        ' from ' + invalid.min + ' to ' + invalid.max + '. Showing the last valid settings.';
      if (!input) return;
    } else {
      input = {};
      for (const field of $('inputs').querySelectorAll('input[type=number]')) {
        input[field.id] = field.valueAsNumber / (field.id.endsWith('_rate') ? 100 : 1);
      }
      $('budget').value = input.reviews;
    }
    $('priorityTotal').textContent = 'Standard repair ' + min(input.downstream_s) +
      ' · Priority repair ' + min(input.downstream_s + input.extra_s);
    const [k, q, ref, rq] = menus.map(menu => menu.value);
    for (const button of pairs) {
      button.setAttribute('aria-pressed', String(button.dataset.pair === [k,q,ref,rq].join(' ')));
    }
    const results = {};
    for (const [code, method] of Object.entries(methods)) {
      results[code] = Object.fromEntries(queues.map(key => [key, estimate(method, key, input)]));
    }
    const a = results[k][q], b = results[ref][rq];
    metric('human', a.human_s, b.human_s, min);
    metric('serial', a.serial_s, b.serial_s, min);
    metric('accuracy', a.accuracy, b.accuracy, pct, true);
    $('summaryNote').textContent = input.reviews + ' reviewed each · Before review ' + a.wrong + ' vs ' + b.wrong +
      ' errors · After review ' + decimal(a.unrepaired) + ' vs ' + decimal(b.unrepaired) + ' expected errors';
    $('accessNote').textContent = a.reads + ' vs ' + b.reads + ' bodies opened · ' +
      a.calls + ' vs ' + b.calls + ' JEV calls';
    $('selected').textContent = label(k,q);
    $('baseline').textContent = label(ref,rq);
    matrix(results, k, q, ref, rq);
    ledger(a,b);
  }

  for (const menu of [...menus, $('measure')]) menu.onchange = render;
  for (const button of pairs) button.onclick = () => choose(...button.dataset.pair.split(' '));
  $('swap').onclick = () => choose($('reference').value, $('refQueue').value, $('choice').value, $('queue').value);
  $('inputs').oninput = e => {
    if (e.target === $('budget')) $('reviews').value = e.target.value;
    render();
  };
  $('inputs').onsubmit = e => e.preventDefault();
  $('restore').onclick = () => { $('inputs').reset(); render(); };
  $('all').onclick = () => { $('reviews').value = $('budget').max; render(); };
  $('none').onclick = () => { $('reviews').value = 0; render(); };
  $('perfect').onclick = () => { $('fix_rate').value = 100; $('spoil_rate').value = 0; render(); };
  $('flat').onclick = () => { $('extra_s').value = 0; render(); };
  $('priority').onclick = () => { $('extra_s').value = 720; render(); };
  render();
  $('app').hidden = false;
}

if (typeof document !== 'undefined') start();
