const profileName='daily-tutor-meko-v1';
const randomId=()=>crypto.randomUUID().replaceAll('-','');
function browserKey(){
  try{return localStorage.getItem(profileName)||'';}catch{return '';}
}
function profile(){
  const key=browserKey(), rows=selected()[kind], from=mode()[0];
  const scope=[direction.selectedIndex,topic.selectedIndex,kind].join(':');
  return {key,rows,from,scope,history:'rounds-v1:'+(key||'local')+':'+scope};
}
function historyFor(p){
  try {const a=JSON.parse(localStorage.getItem(p.history)||'[]');return Array.isArray(a)?a:[];}catch{return [];}
}
function merge(p,incoming){
  const all=new Map(historyFor(p).map(r=>[r.id,r]));
  for(const r of incoming)if([...r.order,...r.missed,...r.before].every(i=>p.rows[i]))all.set(r.id,r);
  const recent=[...all.values()].sort((a,b)=>a.at-b.at).slice(-20);
  localStorage.setItem(p.history,JSON.stringify(recent));
}
function afterRound(r){
  return [...new Set([...r.before.filter(i=>!r.order.includes(i)),...r.missed])];
}
async function exchange(p,round){
  const res=await fetch(mekoApi+'/api/rounds',{method:'POST',credentials:'omit',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({key:p.key,scope:p.scope,round}),
    signal:AbortSignal.timeout(45000)});
  if(!res.ok)throw Error();
  return res.json();
}
function memoryControls(p){
  const box=el('section',undefined,'memory-box'),status=el('p',undefined,'muted');
  box.append(el('h3',p.key?'Meko memory is on':'Practice on this device'));
  box.append(el('p',p.key?'New rounds sync to Meko. Restore this lesson on return. Anyone using this browser profile can access your results.':'By default, results stay here. Turn on Meko to store future quiz times, question order and mistakes online. This creates a separate history tied to this browser. Avoid shared devices.'));
  const tools=el('div',undefined,'memory-tools');
  if(!p.key) tools.append(button('Turn on Meko memory',()=>{
    if(content.querySelector('input:checked')&&!confirm('Start a new quiz with Meko and discard current selections?'))return;
    try{localStorage.setItem(profileName,randomId()+randomId());render();}
    catch{status.textContent='Browser storage is unavailable. Enable it to use Meko.';}
  }));
  else {
    const restore=button('Restore from Meko',async()=>{
      if(content.querySelector('input:checked:not(:disabled)')&&!confirm('Restoring starts a new quiz. Discard the current selections?'))return;
      restore.disabled=true;status.textContent='Checking Meko for this lesson…';
      try{
        const data=await exchange(p);
        if(!box.isConnected||browserKey()!==p.key)return;
        if(!data.rounds.length){status.textContent='No matching rounds yet. Recent saves can take a moment to appear.';return;}
        merge(p,data.rounds);
        render();
        content.querySelector('.memory-box').append(el('p','Meko returned '+data.rounds.length+' matching round(s). The planner uses the latest available result.','notice'));
      }catch{status.textContent='Could not restore. Try again shortly.';}
      finally{restore.disabled=false;}
    });
    tools.append(restore,button('Disconnect this browser',()=>{
      if(!confirm('Remove the browser key and cached Meko rounds? You will lose access to these online records. They remain in Meko.'))return;
      for(const k of Object.keys(localStorage))if(k.startsWith('rounds-v1:'+p.key+':'))localStorage.removeItem(k);
      localStorage.removeItem(profileName);render();
    }));
  }
  tools.append(button('Progress & replay',()=>{view='history';render();}));
  box.append(tools,status);content.append(box);
}
function saveRound(p,r,parent){
  const status=el('p',undefined,'muted');parent.append(status);
  if(p.key!==browserKey()){status.textContent='Browser profile changed. This round was not saved.';return;}
  try{merge(p,[r]);}catch{status.textContent='Could not save this round in your browser.';return;}
  if(!p.key){status.textContent='Saved in this browser.';return;}
  async function send(){
    status.textContent='Saving to Meko…';
    try{
      if(browserKey()!==p.key||!(await exchange(p,r)).accepted)throw Error();
      status.textContent='Meko accepted this round. Use Restore from Meko to check recall.';
    }catch{
      status.textContent='Saved locally. Meko save unconfirmed. ';
      status.append(button('Retry Meko save',send));
    }
  }
  send();
}
