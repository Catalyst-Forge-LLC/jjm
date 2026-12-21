'use strict';

// Match desk_cost.estimate on one batch, with the queue fixed before review.
function estimate(path, input) {
  const {flags, machine_s} = path;
  const {reviews, review_s, correction_s, downstream_s, fix_rate, spoil_rate} = input;
  const sum = values => values.reduce((a,b) => a+b, 0);
  const wrong = sum(flags);
  const caught = sum(flags.slice(0, reviews));
  const escaped = wrong - caught;
  const fixed = caught * fix_rate;
  const introduced = (reviews - caught) * spoil_rate;
  const unrepaired = escaped + (caught - fixed) + introduced;
  const inspection = reviews * review_s;
  const editing = (fixed + introduced) * correction_s;
  const repair = unrepaired * downstream_s;
  const human_s = inspection + editing + repair;
  return {wrong, caught, escaped, fixed, introduced, unrepaired, matches:flags.length-unrepaired,
    raw:100*(1-wrong/flags.length), accuracy:100*(1-unrepaired/flags.length),
    inspection, editing, repair, human_s, machine_s, serial_s:human_s + machine_s};
}

// As in rules_work.economics, compare the decimal times exactly at ties.
function firstCheaper(base, ongoing, ...costs) {
  if (ongoing >= base) return null;
  const parts = [base, ongoing, ...costs].map(value => {
    const [number, exp = '0'] = String(value).split('e');
    const [whole, fraction = ''] = number.split('.');
    return {digits:BigInt(whole + fraction), power:Number(exp) - fraction.length};
  });
  const scale = Math.min(...parts.map(p => p.power));
  const [a, b, ...fees] = parts.map(p => p.digits * 10n ** BigInt(p.power - scale));
  return Number(fees.reduce((x,y) => x+y, 0n) / (a-b) + 1n);
}

function project(model, input) {
  const n = input.batches;
  const base = estimate(model.paths.base, input);
  const totals = {};
  for (const [key, path] of Object.entries(model.paths)) {
    const row = estimate(path, input);
    const approval = key === 'base' ? 0 : model.proposals * input.seconds_per_rule;
    const discovery = key === 'base' ? 0 : model.setup_s;
    const history = key === 'base' || input.existing ? 0 : model.history_s;
    const setup = discovery + history;
    const human = row.human_s * n + approval;
    const machine = row.machine_s * n + setup;
    totals[key] = {...row, approval, discovery, history, human, machine, serial:human+machine,
      checks:row.inspection*n, changes:row.editing*n, repairs:row.repair*n, run:row.machine_s*n,
      human_saved_s:(base.human_s-row.human_s)*n - approval,
      serial_saved_s:(base.serial_s-row.serial_s)*n - approval - setup,
      human_break_even:firstCheaper(base.human_s, row.human_s, approval),
      serial_break_even:firstCheaper(base.serial_s, row.serial_s, approval, setup)};
  }
  return totals;
}

function start() {
  const $ = id => document.getElementById(id);
  const models = JSON.parse($('evidence').textContent);
  const add = (parent, tag, text = '') => {
    const node = document.createElement(tag);
    node.textContent = text;
    parent.append(node);
    return node;
  };
  const number = x => x > 0 && x < .01 ? '<0.01' : String(Number(x.toFixed(2)));
  const time = x => x >= 60 ? number(x/60) + ' min' : number(x) + ' s';
  const percent = x => number(x) + '%';
  const savings = x => Math.abs(x) < 1e-9 ? 'No change' :
    time(Math.abs(x)) + (x > 0 ? ' saved' : ' more');
  const cheaper = x => x === null ? 'Never' : String(x);
  const names = {base:'No rules'};
  for (const o of $('choice').options) names[o.value] = o.textContent;
  const rows = {};
  for (const [key, name] of Object.entries(names)) {
    const row = add($('rows'), 'tr');
    const title = add(row, 'th');
    title.scope = 'row';
    let button;
    if (key === 'base') title.textContent = name;
    else {
      button = add(title, 'button', name);
      button.type = 'button';
      button.onclick = () => { $('choice').value = key; render(); };
    }
    rows[key] = {row, button, cells:Array.from({length:4}, () => add(row,'td'))};
  }

  function metric(id, value, change, note) {
    $(id).textContent = value;
    const diff = $(id+'Diff');
    diff.textContent = note;
    diff.className = Math.abs(change) < 1e-9 ? '' : change > 0 ? 'less' : 'more';
  }

  function table(id, a, b, fields) {
    $(id).replaceChildren();
    for (const [label, key, format, total] of fields) {
      const row = add($(id), 'tr');
      if (total) row.className = 'total';
      add(row, 'th', label).scope = 'row';
      add(row, 'td', format(a[key]));
      add(row, 'td', format === savings || format === cheaper ? '—' : format(b[key]));
    }
  }

  let input;
  function render() {
    const invalid = $('inputs').querySelector('input:invalid');
    $('problem').hidden = !invalid;
    if (invalid) {
      $('problem').textContent = 'Enter a whole number from ' + invalid.min + ' to ' + invalid.max +
        '. Results use the last valid assumptions.';
      if (!input) return;
    } else {
      input = {existing:$('existing').checked};
      for (const field of $('inputs').querySelectorAll('input[type=number]')) {
        input[field.id] = field.valueAsNumber / (field.id.endsWith('_rate') ? 100 : 1);
      }
      $('budget').value = input.reviews;
    }
    const model = models[$('model').value];
    for (const option of $('choice').options) {
      option.hidden = option.disabled = !model.paths[option.value];
    }
    if (!model.paths[$('choice').value]) $('choice').value = 'screen';
    const key = $('choice').value;
    const results = project(model, input);
    const a = results[key], b = results.base;
    metric('human', time(a.human), a.human_saved_s, savings(a.human_saved_s));
    metric('serial', time(a.serial), a.serial_saved_s, savings(a.serial_saved_s));
    const diff = a.accuracy - b.accuracy;
    metric('accuracy', percent(a.accuracy), diff, Math.abs(diff) < 1e-9 ? 'Same as no rules' :
      number(Math.abs(diff)) + (diff > 0 ? ' points higher' : ' points lower'));
    const batches = input.batches + (input.batches === 1 ? ' batch' : ' batches');
    $('summaryNote').textContent = (key === 'balance' ? 'Exploratory · ' : '') +
      'Compared with no rules over ' + batches + ' · ' +
      input.reviews + ' checks per batch · ' + time(a.approval) + ' for draft inspection once';
    $('screenNote').textContent = model.name + ' · ' + model.screened + ' of ' + model.proposals +
      ' drafts met the strict screen. ' +
      (model.paths.balance ? model.balanced + ' met the exploratory 3-to-1 screen. ' : '') +
      'Times cover ' + batches + '.';
    $('balanceNote').hidden = !model.paths.balance;
    for (const [code, {row, button, cells}] of Object.entries(rows)) {
      const r = results[code];
      row.hidden = !r;
      if (!r) continue;
      row.className = code === key ? 'total' : '';
      if (button) button.setAttribute('aria-pressed', String(code === key));
      [percent(r.raw), percent(r.accuracy), time(r.human), time(r.serial)]
        .forEach((v, i) => { cells[i].textContent = v; });
    }
    $('selected').textContent = $('selectedTime').textContent = names[key];
    $('horizon').textContent = 'Total for ' + batches;
    table('quality', a, b, [
      ['Raw accuracy','raw',percent], ['Errors before review','wrong',number],
      ['Errors inside review','caught',number], ['Errors outside review','escaped',number],
      ['Expected fixes','fixed',number], ['New mistakes','introduced',number],
      ['Errors left','unrepaired',number], ['Matches after review','matches',number],
      ['After-review accuracy','accuracy',percent,true]
    ]);
    table('timeRows', a, b, [
      ['Past predictions','history',time], ['Discovery and validation','discovery',time],
      ['Batch processing','run',time], ['Machine time','machine',time,true],
      ['Inspect drafts once','approval',time], ['Check answers','checks',time],
      ['Edit answers','changes',time], ['Later repairs','repairs',time],
      ['Human time','human',time,true], ['Serial completion','serial',time,true],
      ['Human time vs baseline','human_saved_s',savings], ['Serial time vs baseline','serial_saved_s',savings],
      ['First cheaper batch count · human','human_break_even',cheaper],
      ['First cheaper batch count · serial','serial_break_even',cheaper]
    ]);
  }

  $('choice').onchange = $('model').onchange = render;
  $('inputs').oninput = event => {
    if (event.target === $('budget')) $('reviews').value = $('budget').value;
    render();
  };
  $('inputs').onsubmit = event => event.preventDefault();
  $('restore').onclick = () => {
    $('inputs').reset();
    $('model').value = 'jev';
    $('choice').value = 'screen';
    render();
  };
  $('none').onclick = () => { $('reviews').value = 0; render(); };
  $('all').onclick = () => { $('reviews').value = $('budget').max; render(); };
  $('one').onclick = () => { $('batches').value = 1; render(); };
  $('ten').onclick = () => { $('batches').value = 10; render(); };
  $('perfect').onclick = () => { $('fix_rate').value = 100; $('spoil_rate').value = 0; render(); };
  render();
  $('app').hidden = false;
}

if (typeof document !== 'undefined') start();
