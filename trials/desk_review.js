// The response file contains only completed choices and active time, never article text.
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const {items, manifest_digest, options} = JSON.parse($('exercise').textContent);
  const labels = {...options, defer: 'Defer'};
  const total = items.length;
  let saved = {kind: 'jjm.desk-review.v1', manifest_digest, total, responses: [], corrections: []};
  const second = () => saved.responses.length === total;
  const rows = () => second() ? saved.corrections : saved.responses;
  let active = null;
  let started = null;
  let ticker;
  const seconds = ms => (ms / 1000).toFixed(1) + ' s';

  function show(panel) {
    for (const id of ['rest', 'story', 'paused']) $(id).hidden = panel !== id;
  }

  function progress(completedFirst = false) {
    const n = completedFirst ? total : rows().length;
    $('phase').textContent = second() && !completedFirst ? 'Second look' : 'First pass';
    $('count').textContent = n + ' of ' + total + ' submitted';
    $('progress').value = n;
  }

  function between() {
    show('rest');
    $('message').textContent = '';
    $('load').hidden = true;
    $('download').hidden = false;
    $('next').hidden = rows().length === total;
    const optional = second() && !saved.corrections.length;
    progress(optional);
    const full = saved.corrections.length === total;
    const batch = optional ? saved.responses : rows();
    const elapsed = batch.reduce((sum, r) => sum + r.elapsed_ms, 0);
    const deferred = batch.filter(r => r.choice === 'defer').length;
    const phase = second() && !optional ? 'Second look' : 'First pass';
    $('heading').textContent = full ? 'Review complete' : optional ? 'First pass complete' : 'Answer recorded';
    $('instructions').textContent = phase + ' · ' + batch.length + ' recorded · ' + deferred +
      ' deferred · ' + seconds(elapsed) + ' active';
    $('details').textContent = full
      ? 'Download your results to keep both passes. Your original choices are still included.'
      : optional
      ? 'Download your answers now or take an optional second look at each story in order. ' +
        'You’ll see your first choice. Choose again to confirm it or make a change. This time is measured separately.'
      : 'The clock is stopped. Continue when you’re ready or download your progress to finish later.';
    $('next').textContent = optional ? 'Start second look' : 'Next headline';
    $('heading').focus();
  }

  function runClock() {
    show('story');
    $('title').focus();
    started = performance.now();
    const tick = () => { $('clock').textContent = seconds(active.elapsed_ms + performance.now() - started); };
    tick();
    ticker = setInterval(tick, 200);
  }

  function stopClock() {
    active.elapsed_ms += performance.now() - started;
    started = null;
    clearInterval(ticker);
  }

  $('next').onclick = event => {
    if (active || document.hidden || rows().length === total || event.detail > 1) return;
    progress();
    const i = rows().length;
    const item = items[i];
    active = {id: item.id, elapsed_ms: 0, lead_opened: false, interruptions: 0};
    $('index').textContent = 'Headline ' + (i + 1) + ' of ' + total;
    $('title').textContent = item.title;
    $('reveal').hidden = !item.lead.trim();
    $('lead').hidden = true;
    $('lead').textContent = '';
    $('previous').hidden = !second();
    $('previous').textContent = second() ? 'Your first choice was ' + labels[saved.responses[i].choice] + '.' : '';
    runClock();
  };

  $('reveal').onclick = () => {
    if (started === null) return;
    active.lead_opened = true;
    $('lead').textContent = items[rows().length].lead;
    $('lead').hidden = false;
    $('reveal').hidden = true;
    $('lead').focus();
  };

  function pause() {
    if (started === null) return;
    stopClock();
    active.interruptions++;
    show('paused');
    $('breaks').textContent = seconds(active.elapsed_ms) + ' active · Interruptions ' + active.interruptions;
    $('resume').focus();
  }

  $('pause').onclick = pause;
  document.onvisibilitychange = () => { if (document.hidden) pause(); };
  $('resume').onclick = () => {
    if (active && started === null && !document.hidden) runClock();
  };

  for (const [choice, label] of Object.entries(labels)) {
    const button = document.createElement('button');
    button.textContent = label;
    button.onclick = () => {
      if (started === null || document.hidden) return;
      stopClock();
      rows().push({...active, choice, elapsed_ms: Math.round(active.elapsed_ms)});
      active = null;
      between();
    };
    $('choices').append(button);
  }

  $('download').onclick = () => {
    if (active || !saved.responses.length) return;
    const file = new Blob([JSON.stringify(saved, null, 2) + '\n'], {type: 'application/json'});
    const link = document.createElement('a');
    link.download = 'jjm-review-' + saved.responses.length + '-' + saved.corrections.length + '.json';
    link.href = URL.createObjectURL(file);
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
    $('message').textContent = 'Check Downloads for ' + link.download + ' before closing this tab.';
  };

  // A resume file must be a prefix of this exact exercise, with no gaps or reordered IDs.
  function compatible(data) {
    const keys = (value, fields) => value && Object.keys(value).sort().join(',') === fields;
    const whole = value => Number.isSafeInteger(value) && value >= 0;
    const prefix = list => Array.isArray(list) && list.length <= total && list.every((r, i) =>
      keys(r, 'choice,elapsed_ms,id,interruptions,lead_opened') && r.id === items[i].id &&
      typeof r.choice === 'string' && Object.hasOwn(labels, r.choice) &&
      whole(r.elapsed_ms) && whole(r.interruptions) && typeof r.lead_opened === 'boolean' &&
      (!r.lead_opened || !!items[i].lead.trim()));
    return keys(data, 'corrections,kind,manifest_digest,responses,total') && data.kind === saved.kind &&
      data.manifest_digest === manifest_digest && data.total === total &&
      prefix(data.responses) && data.responses.length > 0 && prefix(data.corrections) &&
      (data.responses.length === total || data.corrections.length === 0);
  }

  $('load').onclick = () => $('file').click();
  $('file').onchange = async () => {
    const file = $('file').files[0];
    if (!file || active || saved.responses.length) return;
    $('next').disabled = $('load').disabled = true;
    try {
      const data = JSON.parse(await file.text());
      if (!compatible(data)) throw new Error();
      saved = data;
      between();
      $('heading').textContent = 'Progress restored';
    } catch {
      $('message').textContent = 'Could not resume. Choose a JSON download from this exact exercise.';
    } finally {
      $('next').disabled = $('load').disabled = false;
      $('file').value = '';
    }
  };
  progress();
  $('next').disabled = $('load').disabled = false;
})();
