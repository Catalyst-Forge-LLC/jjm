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
  function view(){
    const id=location.hash.slice(1);
    const second=id==='incidents'||buttons.has(id);
    $('upgradeTrial').hidden=second;
    $('handoff').hidden=!second;
    $('export').onclick=second?incidentExport:exportOriginal;
    document.title=second?'Incident review with AutoTrust JEV · JJM':originalTitle;
    document.querySelector('.identity span').textContent=second?'Incident review':'Accuracy report';
    for(const a of $('studies').children){
      if((a.hash==='#incidents')===second)a.setAttribute('aria-current','page');
      else a.removeAttribute('aria-current');
    }
    if(second)show(buttons.has(id)?id:'incident-14');
    else if($('analysis').open)draw();
  }
  window.addEventListener('hashchange',view);
  view();
})();
