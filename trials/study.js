// Only the frozen study loads this extension. No CSV content is interpreted as markup.
(()=>{
  const {control,incident}=data;
  const save=(name,value)=>download(name+'.json',JSON.stringify(value,null,2),'application/json');
  document.querySelector('.changes h2').textContent='What changed with the JJM upgrade?';
  set('directScore',pct(control.correct/n)+' · '+control.correct+'/'+n);
  set('prefix',control.header);
  const proofs={
    'log-11':'Sealing preceded the 12:10 weighing. It could not have happened at 12:11.',
    'log-19':'The two upper bounds add to 19 sheets. The claim requires at least 20.'
  };
  for(const id of control.changed){
    const item=control.rows.find(r=>r.id===id);
    const box=add($('flips'),'div');
    add(box,'strong',item.claim);
    add(box,'p',proofs[id]);
  }
  backendComparison.standalone={name:'AutoTrust JEV',correct:control.correct,accuracy:control.correct/n,
    changedWithHeader:control.changed.length,identicalInputMatches:n};
  const explanation=$('explanation');
  const note=add(explanation,'p','The local checker and the 24 controlled examples were developed together. Rules alone could decide this set. We also sent the same claims directly to the pinned JEV model with and without the JJM record header. All 48 direct responses repeated in reverse order.');
  explanation.firstChild.after(note);
  const evidence=add(explanation,'button','Download 24 cases and scores · JSON','quiet');
  evidence.onclick=()=>save('jjm-log-evidence',{...control,rows:control.rows.map((r,i)=>({...r,
    original:models[data.baseline].results[i],upgrade:models[0].results[i]}))});

  const {queues}=incident;
  const proofsById={
    'incident-03':'Both followed the alert. The log never orders the freeze and rollback.',
    'incident-06':'09:00 at UTC+02 is 07:00 UTC. The events were simultaneous.',
    'incident-11':'06:18 at UTC+05:30 is 00:48 UTC. The timestamps match.',
    'incident-13':'East could have 40 errors and West 0, or East 40 and West 12. Both fit.',
    'incident-14':'28 + 72 = 100. The claim requires more than 100.',
    'incident-20':'Even the minimum is 560 + 440 = 1,000. The claim requires less.',
    'incident-21':'Retries and failures are different counters. Core’s failure count is unknown.'
  };
  const labels={supported:'Supported',contradicted:'Contradicted',not_observable:'Undetermined'};
  const buttons=new Map();
  const byGap=incident.rows.map(item=>{
    const [first,second]=Object.values(item.raw.weights).sort((a,b)=>b-a);
    return {id:item.id,first,gap:first-second};
  }).sort((a,b)=>a.gap-b.gap||a.id.localeCompare(b.id));
  function show(id){
    const item=incident.rows.find(r=>r.id===id);
    for(const [key,button] of buttons)button.setAttribute('aria-pressed',String(key===id));
    const held=queues.direct.held.includes(id);
    set('incidentCase','Claim '+id.slice(-2)+' · '+item.topic);
    set('assertion',item.claim);
    set('sourceLog',item.record);
    $('byScore').className=held?'right':'wrong';
    set('scoreGate','JEV by score · '+(held?'Held':'Missed'));
    const rank=byGap.findIndex(r=>r.id===id);
    const {first,gap}=byGap[rank];
    set('scoreReason','“'+labels[item.raw.selected]+'” scored '+first.toFixed(3)+'. Its lead of '+
      gap.toFixed(3)+' put this claim at #'+(rank+1)+' in the review queue.');
    set('checkReason',labels[item.check]+'. '+proofsById[id]);
  }
  for(const id of queues.direct.wrong){
    const button=add($('mistakes'),'button');
    const held=queues.direct.held.includes(id);
    button.setAttribute('aria-label','Claim '+id.slice(-2)+'. JEV by score '+(held?'held':'missed')+'. JJM held.');
    add(button,'small',id.slice(-2));
    for(const caught of [held,queues.jjm.held.includes(id)])add(button,'b',caught?'●':'×',caught?'right':'wrong');
    buttons.set(id,button);
    button.onclick=()=>show(id);
  }
  const names={direct:'JEV · smallest score gap',jjm:'JJM + JEV · rule disagreement',
    top:'JEV · lowest winning score',matched:'JEV · score gap with JJM header',
    directRules:'Direct JEV · same rules',sixDirect:'JEV · six slots by score gap',sixJJM:'JJM + JEV · six slots by rules first'};
  for(const [key,name] of Object.entries(names)){
    const tr=add($('strategies'),'tr');
    add(tr,'th',name).scope='row';
    add(tr,'td',queues[key].held.length);
    add(tr,'td',queues[key].escaped.length);
  }
  $('saveIncidents').onclick=()=>save('jjm-incident-evidence',{...incident,header:control.header,
    instructions:control.instructions,strategies:names});
  const originalTitle=document.title,exportOriginal=$('export').onclick;
  const incidentExport=()=>save('jjm-incident-summary',{model:incident.model,cases:incident.rows.length,
    correct:incident.rows.length-queues.direct.wrong.length,strategies:names,queues});
  const field=data.field;
  const group=$('cohort');
  const choices={all:field.groups.all,stress:field.stress.groups.all,...field.groups};
  for(const [key,g] of Object.entries(choices)){
    const text=({all:'First test',stress:'No phase words · new providers',other:'Without Twilio',ambiguous:'No unique phase word'})[key]||key;
    group.add(new Option(text+' · '+g.total,key));
  }
  const titles={direct:'JEV · score gap',jjm:'JJM + JEV · disagreement',top:'JEV · lowest top score',
    header:'JEV · JJM header, gap',cpu:'CPU · score gap',directPeer:'Direct JEV + same peer',
    fixedDirect:'JEV · score gap',fixedJJM:'JJM + JEV · peer first',fixedDirectPeer:'Direct JEV + same peer',
    fixedCPU:'CPU · score gap'};
  const variants={raw:'Direct JEV',jjm:'JEV inside JJM',cpu:'CPU alone',keyword:'Keyword rule',rawBlend:'Direct JEV blend',
    jjmBlend:'JJM + JEV blend',raw70:'CPU first · 0.70 → direct JEV',jjm70:'CPU first · 0.70 → JJM + JEV',
    raw90:'CPU first · 0.90 → direct JEV',jjm90:'CPU first · 0.90 → JJM + JEV'};
  function line(id,name,values){
    const tr=add($(id),'tr');
    add(tr,'th',name).scope='row';
    for(const value of values)add(tr,'td',value);
  }
  function fieldChart(){
    const g=choices[group.value],q=g.queues;
    $('hardTest').setAttribute('aria-pressed',String(group.value==='stress'));
    const plain=g.decisions.raw,routed=g.decisions.jjm70;
    $('routes').replaceChildren();
    for(const [name,policy] of [['AutoTrust JEV alone',plain],['JJM · CPU first',routed]]){
      const row=add($('routes'),'div',undefined,'route');
      const head=add(row,'div',undefined,'between');
      add(head,'b',name);
      add(head,'strong',policy.calls+' JEV calls');
      const track=add(row,'div',undefined,'errTrack');
      track.setAttribute('aria-hidden','true');
      add(track,'div',undefined,'queued').style.width=pct(policy.calls/g.total);
      add(row,'div',policy.correct+' of '+g.total+' labels matched · '+pct(policy.correct/g.total)+' accuracy','queueKey');
    }
    const saved=plain.calls-routed.calls;
    set('callOutcome','The CPU handled '+saved+' of '+g.total+' updates ('+pct(saved/g.total)+
      '). Across the full group, JJM corrected '+g.routeWins+(g.routeWins===1?' error':' errors')+
      ' and introduced '+g.routeLosses+' compared with direct JEV.');
    const range=(group.value==='stress'?field.stress:field).interval;
    set('intervalNote','For the full '+(group.value==='stress'?'89':'253')+'-update test, we resampled whole incidents 5,000 times. The middle 95% of differences in errors missed per 100 updates ran from '+range[0]+' to '+range[1]+
      ' (direct JEV minus JJM, equal review count). This measures review variability within this sample.');
    const count=q.jjm.reviews;
    set('queueIntro',g.total+' updates across '+g.incidents+' incidents · '+count+' reviews each');
    for(const id of ['queueBars','nativeRows','fixedRows','fieldAccuracy'])$(id).replaceChildren();
    const limit=Math.max(q.direct.errors,q.jjm.errors,1);
    for(const [name,m] of [['AutoTrust JEV alone',q.direct],['JJM + AutoTrust JEV',q.jjm]]){
      const box=add($('queueBars'),'div',undefined,'queueRow');
      const head=add(box,'div',undefined,'between');
      add(head,'strong',name);
      add(head,'b',m.escaped+' missed');
      const track=add(box,'div',undefined,'errTrack');
      track.setAttribute('aria-hidden','true');
      for(const [key,cls] of [['caught','queued'],['escaped','missed']])
        add(track,'div',undefined,cls).style.width=100*m[key]/limit+'%';
      const key=add(box,'div',undefined,'queueKey');
      add(key,'span',m.caught+' of '+m.errors+' errors flagged','right');
      add(key,'span',m.unnecessary+' correct answers flagged');
    }
    const delta=q.direct.escaped-q.jjm.escaped;
    set('queueOutcome',delta?'At this review budget, JJM left '+Math.abs(delta)+(delta>0?' fewer ':' more ')+
      (Math.abs(delta)===1?'error':'errors')+' outside review.':'Both queues left the same number of errors outside review.');
    for(const [key,title] of Object.entries(titles)){
      const m=q[key];
      line(key.startsWith('fixed')?'fixedRows':'nativeRows',title,[m.errors,m.reviews,m.escaped]);
    }
    for(const [key,name] of Object.entries(variants)){
      const m=g.decisions[key];
      line('fieldAccuracy',name,[m.correct,pct(m.correct/g.total),m.calls]);
    }
  }
  $('hardTest').onclick=()=>{
    group.value=group.value==='stress'?'all':'stress';
    fieldChart();
    group.focus();
  };
  group.onchange=fieldChart;
  fieldChart();
  $('fieldSave').onclick=()=>save('jjm-public-updates',{...field,strategies:titles,variants});
  const fieldExport=()=>save('jjm-public-summary',{group:group.value,...choices[group.value],strategies:titles,variants});
  function view(){
    const id=location.hash.slice(1);
    const tab=['upgrade','public'].includes(id)?id:'incidents';
    const config={
      incidents:['handoff','Incident review','Incident review with AutoTrust JEV · JJM',incidentExport],
      public:['fieldStudy','Public data','253 public incident updates · JJM',fieldExport],
      upgrade:['upgradeTrial','Accuracy report',originalTitle,exportOriginal]
    };
    for(const [name,[section]] of Object.entries(config))$(section).hidden=name!==tab;
    const [,name,title,action]=config[tab];
    $('export').onclick=action;
    document.title=title;
    document.querySelector('.identity span').textContent=name;
    for(const a of $('studies').children){
      if(a.hash==='#'+tab)a.setAttribute('aria-current','page');
      else a.removeAttribute('aria-current');
    }
    if(tab==='incidents')show(buttons.has(id)?id:'incident-14');
    if(tab==='upgrade'&&$('analysis').open)draw();
  }
  window.addEventListener('hashchange',view);
  view();
})();
