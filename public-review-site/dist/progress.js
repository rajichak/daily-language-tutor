function renderProgress(){
  const p=profile(),list=historyFor(p);
  const back=button('Back to practice',()=>{view='practice';render();});
  const bar=el('div',undefined,'toolbar');
  bar.append(el('h2','Progress & replay'),back);
  content.append(bar,el('p',[direction.value,selected().name,kind,p.key?'Meko profile':'Local profile'].join(' · '),'muted'));
  if(!list.length){
    content.append(el('p','Complete a quiz to see results here.'+(p.key?' You can also restore earlier rounds from Practice.':''),'notice'));
    return;
  }
  const score=r=>r.order.length-r.missed.length;
  const percent=r=>100*score(r)/r.order.length;
  const stamp=r=>new Date(r.at).toLocaleString();
  const grid=el('div',undefined,'grid');
  const overview=el('section',undefined,'card'), replay=el('section',undefined,'card');
  grid.append(overview,replay);content.append(grid);
  overview.append(el('h3','Quiz accuracy'));
  if(list.length>1){
    const diff=Math.round((percent(list.at(-1))-percent(list[0]))*10)/10;
    overview.append(el('p',Math.round(percent(list[0]))+'% to '+Math.round(percent(list.at(-1)))+'% · '+(diff>0?'+':'')+diff+' percentage points','notice'));
  }else overview.append(el('p','Complete another round to compare scores.'));
  overview.append(el('p','Up to 20 recent rounds for this lesson and mode. Question sets may vary.','muted'));
  const pick=el('select'), label=el('label','Choose a round');
  list.forEach((r,i)=>{
    const line=el('div',undefined,'score-line'),meter=el('progress');
    meter.max=r.order.length;meter.value=score(r);meter.setAttribute('aria-label','Round '+(i+1)+' correct answers');
    line.append(el('span',stamp(r)),meter,el('strong',score(r)+'/'+r.order.length));overview.append(line);
    const option=el('option','Round '+(i+1)+' · '+stamp(r));option.value=i;pick.append(option);
  });
  pick.value=list.length-1;label.append(pick);
  const stage=el('div');replay.append(el('h3','Decision replay'),label,stage);
  let step=0;
  function show(){
    const r=list[Number(pick.value)],next=afterRound(r);
    const names=ids=>ids.map(i=>p.rows[i][p.from]).join(', ')||'None';
    const retried=r.order.filter(i=>r.before.includes(i));
    const fixed=retried.filter(i=>!r.missed.includes(i));
    const phases=[
      ['Planner',retried.length?'Previous mistakes came first.':'No prior mistakes were due in this round.','Question order',r.order],
      ['Assessment',score(r)+' of '+r.order.length+' answers matched the lesson.','Missed items',r.missed],
      ['Learning',fixed.length+' of '+retried.length+' retries correct. Correct retries leave the review list.','Next review',next]
    ];
    const [name,why,what,items]=phases[step];
    stage.replaceChildren(el('p','Step '+(step+1)+' of 3 · '+name,'notice'),el('p',why),el('strong',what),el('p',names(items)));
    if(step===2&&fixed.length)stage.append(el('p','Corrected this round · '+names(fixed)));
    const controls=el('div',undefined,'memory-tools');
    if(step)controls.append(button('Previous step',()=>{step--;show();}));
    controls.append(button(step===2?'Replay again':'Next step',()=>{step=(step+1)%3;show();}));
    stage.append(controls,el('p','Replay uses the saved round and leaves your results unchanged.','muted'));
  }
  pick.addEventListener('change',()=>{step=0;show();});show();
}
