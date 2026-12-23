const byId = id => document.getElementById(id);
const modes = [[0,1,3],[0,2,4],[2,1,3],[1,2,4]];
const speechLanguages = ['en-IN','ta-IN','te-IN'];
const mekoApi = 'https://language-tutor-meko-demo-api-raji.diceddecor16.chatgpt.site';
async function fetchMeko(path) {
  const response = await fetch(mekoApi + path, {signal:AbortSignal.timeout(45000)});
  if (!response.ok) throw Error('Meko is unavailable');
  return response.json();
}
let currentAudio;
function listen(text, language, recording) {
  if (currentAudio) { currentAudio.pause(); currentAudio = null; }
  if (recording) {
    const clip = typeof recording === 'string' ? {src:recording} : recording;
    const audio = currentAudio = new Audio(clip.src);
    if (clip.start !== undefined) {
      audio.currentTime = clip.start;
      const stopAtEnd = () => {
        if (audio.paused || currentAudio !== audio) return;
        if (audio.currentTime >= clip.end) { audio.pause(); return; }
        requestAnimationFrame(stopAtEnd);
      };
      audio.addEventListener('playing', () => requestAnimationFrame(stopAtEnd), {once:true});
    }
    currentAudio.play().catch(() => alert('Audio could not play. Check your connection and try again.'));
    return;
  }
  if (!('speechSynthesis' in window)) {
    alert('Speech playback is unavailable in this browser. Try Chrome or Edge.');
    return;
  }
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = speechLanguages[language];
  const voices = window.speechSynthesis.getVoices();
  const voice = voices.find(v => v.lang.replace('_','-').toLowerCase() === utterance.lang.toLowerCase())
    || voices.find(v => v.lang.toLowerCase().startsWith(utterance.lang.slice(0,2)));
  if (voice) utterance.voice = voice;
  utterance.rate = 0.85;
  utterance.onerror = event => {
    if (event.error !== 'canceled' && event.error !== 'interrupted')
      alert('Speech could not play. Check that a voice for this language is installed.');
  };
  window.speechSynthesis.speak(utterance);
}
let topics = [], view = 'learn', kind = 'words', query = '', questions = [];
const direction = byId('direction'), topic = byId('topic'), content = byId('content');
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function button(text, action, active) {
  const b = el('button', text);
  b.type = 'button';
  if (active !== undefined) b.setAttribute('aria-pressed', String(active));
  b.addEventListener('click', action);
  return b;
}
function mode() { return modes[direction.selectedIndex]; }
function selected() { return topics[topic.selectedIndex]; }
function renderCards(rows) {
  const grid = el('div', undefined, 'grid');
  const [from,to,pron] = mode();
  for (const row of rows) {
    const card = el('article', undefined, 'card');
    card.append(el('p', row[from], 'source'), el('p', row[to], 'target'));
    const audio = el('div', undefined, 'audio-actions');
    audio.append(button('🔊 Listen to translation', () => listen(row[to], to, row[6 + to])),
      button('🔊 Listen to original', () => listen(row[from], from, row[6 + from])));
    card.append(audio);
    card.append(el('p', 'Pronunciation · ' + row[pron], 'pron'));
    if (from === 1 && to === 2) card.append(el('p', 'தமிழ் உச்சரிப்பு · ' + row[5], 'pron'));
    grid.append(card);
  }
  return grid;
}
function renderLearn() {
  const bar = el('div', undefined, 'toolbar');
  bar.append(el('h2', selected().name));
  const chips = el('div', undefined, 'chips');
  for (const [key,label] of [['words','Words & phrases'],['sentences','Sentences']])
    chips.append(button(label, () => { kind = key; query = ''; render(); }, kind === key));
  bar.append(chips); content.append(bar);
  const search = el('input'); search.type = 'search'; search.placeholder = 'Search all English, Tamil or Telugu lessons';
  search.setAttribute('aria-label','Search all lessons'); search.value = query;
  const wrap = el('div', undefined, 'search'); wrap.append(search); content.append(wrap);
  const results = el('div'); content.append(results);
  function updateResults() {
    results.replaceChildren();
    const q = query.trim().toLocaleLowerCase();
    const rows = q ? topics.flatMap(t => [...t.words,...t.sentences]).filter(r =>
      r.slice(0,3).some(s => s.toLocaleLowerCase().includes(q))) : selected()[kind];
    results.append(el('p', rows.length + ' results', 'muted'));
    if (rows.length) results.append(renderCards(rows));
    else results.append(el('p','No matching lessons. Try another search.','notice'));
  }
  search.addEventListener('input', () => { query = search.value; updateResults(); });
  updateResults();
}
function shuffled(items) {
  const a = [...items];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1)); [a[i],a[j]] = [a[j],a[i]];
  }
  return a;
}
const itemKey = row => JSON.stringify(row.slice(0,3));
const assessmentAgent = {
  assess(questions, answers, target) {
    return questions.filter((q,i) => answers.get('q'+i) !== q.row[target]).map(q => q.row);
  }
};
const learningAgent = {
  load(scope) {
    try { return JSON.parse(localStorage.getItem(scope) || '[]'); } catch { return []; }
  },
  update(scope, questions, missed) {
    const active = new Set(this.load(scope));
    for (const q of questions) active.delete(itemKey(q.row));
    for (const row of missed) active.add(itemKey(row));
    try { localStorage.setItem(scope, JSON.stringify([...active])); return true; }
    catch { return false; }
  }
};
const plannerAgent = {
  plan(rows, active) {
    const missed = new Set(active);
    return [...rows].sort((a,b) => Number(!missed.has(itemKey(a))) - Number(!missed.has(itemKey(b)))).slice(0,10);
  }
};
function showPlan(parent, baseline, review, from) {
  const plan = plannerAgent.plan(baseline, review);
  const section = el('section', undefined, 'handoff');
  section.append(el('h3','How memory shapes your next round'));
  section.append(el('p',review.length ? 'Both lists start with the same shuffle. The planner moves review items to the front.' : 'Your review list is empty, so the planner keeps the shuffled order.', 'muted'));
  const pair = el('div', undefined, 'grid');
  for (const [title, list] of [['Without memory', baseline], ['With memory', plan]]) {
    const card = el('div', undefined, 'card');
    const order = el('ol');
    for (const row of list.slice(0,3)) {
      const li = el('li',row[from]);
      if (review.includes(itemKey(row))) li.append(el('strong',' · Review','review-tag'));
      order.append(li);
    }
    card.append(el('h3',title),order);
    pair.append(card);
  }
  section.append(pair, el('p','First three questions shown. Review history stays in this browser for this topic, language direction and practice type.', 'muted'));
  parent.append(section);
}
function renderPractice(order) {
  const bar = el('div', undefined, 'toolbar');
  bar.append(el('h2', 'Practice · ' + selected().name));
  const chips = el('div', undefined, 'chips');
  for (const [key,label] of [['words','Words & phrases'],['sentences','Sentences']])
    chips.append(button(label, () => { kind = key; render(); }, kind === key));
  bar.append(chips); content.append(bar);
  const [from,to] = mode(), rows = selected()[kind];
  const pool = [...new Set(topics.flatMap(t => t[kind].map(r => r[to])))];
  const scope = 'daily-tutor-learning:' + JSON.stringify([direction.value,selected().name,kind]);
  const p = profile(), last = historyFor(p).at(-1);
  memoryControls(p);
  const active = p.key ? (last ? afterRound(last).map(i=>itemKey(rows[i])) : []) : learningAgent.load(scope);
  if (active.length) content.append(el('p','Your planner prioritises previous mistakes in this practice.','notice'));
  questions = plannerAgent.plan(order || shuffled(rows), active).map(row => ({
    row, options: shuffled([row[to], ...shuffled(pool.filter(v => v !== row[to])).slice(0,3)])
  }));
  const form = el('form', undefined, 'quiz');
  form.append(el('p','Choose the translation for each question.','muted'));
  questions.forEach((q,i) => {
    const card = el('fieldset', undefined, 'card');
    card.append(el('legend', (i+1) + '. ' + q.row[from]));
    q.options.forEach(value => {
      const label = el('label'), radio = el('input'); radio.type = 'radio'; radio.name = 'q'+i;
      radio.value = value; radio.required = true; label.append(radio, document.createTextNode(value)); card.append(label);
    });
    form.append(card);
  });
  const submit = el('button','Check answers','primary'); submit.type = 'submit'; form.append(submit);
  const result = el('div'); form.append(result);
  form.addEventListener('submit', event => {
    event.preventDefault();
    const data = new FormData(form);
    const missed = assessmentAgent.assess(questions, data, to);
    if(submit.disabled)return;
    const record={id:randomId(),at:Date.now(),order:questions.map(q=>rows.indexOf(q.row)),
      missed:missed.map(row=>rows.indexOf(row)),before:rows.flatMap((row,i)=>active.includes(itemKey(row))?[i]:[])};
    const saved = p.key || learningAgent.update(scope, questions, missed);
    const score = questions.length - missed.length;
    result.replaceChildren(el('p', 'Score · ' + score + '/' + questions.length, 'notice'));
    const review = afterRound(record).map(i=>itemKey(rows[i]));
    const baseline = shuffled(rows);
    const retried = questions.filter(q => active.includes(itemKey(q.row)));
    const cleared = retried.filter(q => !missed.includes(q.row)).length;
    const flow = el('div',undefined,'agent-flow');
    for (const [name, detail] of [
      ['1 · Assessment', missed.length + ' missed this round'],
      ['2 · Learning', saved ? (retried.length ? cleared + ' of ' + retried.length + ' retries correct' : 'Review list updated') : 'Could not save in this browser'],
      ['3 · Planner', review.length + ' to review next']
    ]) {
      const step = el('div'); step.append(el('strong',name),el('div',detail)); flow.append(step);
    }
    result.append(flow);
    saveRound(p,record,result);
    showPlan(result, baseline, review, from);
    submit.disabled = true;
    for (const radio of form.querySelectorAll('input')) radio.disabled = true;
    if (missed.length) result.append(renderCards(missed));
    result.append(button('Replay this round',()=>{view='history';render();content.scrollIntoView();}));
    result.append(button('Try another practice', () => { content.replaceChildren(); renderPractice(baseline); content.scrollIntoView(); }));
    result.scrollIntoView({block:'nearest'});
  });
  content.append(form);
}
function renderMeko() {
  content.append(el('h2','Meko integration'));
  content.append(el('p','Audit shows synthetic examples. Turn on Meko memory in Practice to save new rounds and restore them in this browser. Progress & replay shows your own rounds.','notice'));
  content.append(el('h3','How three agents share a review list'),el('p','Assessment identifies missed translations. Learning saves those items and removes correct retries. The planner reads that list before choosing your next questions.'));
  content.append(button('Try it in Practice', () => { view = 'practice'; render(); }));
  const status = el('p','');
  content.append(button('Check live Meko connection', async () => {
    status.textContent = 'Connecting to Meko…';
    try { const traces = await fetchMeko('/api/traces'); status.textContent = 'Connected to Meko. ' + traces.length + ' synthetic decisions available.'; }
    catch { status.textContent = 'Meko is unavailable. Please try again.'; }
  }), status);
  content.append(el('p','Export the lesson content below, then upload it to your Meko datapack. In VS Code, open the local tutor and select Meko to search its knowledge and retrieve saved progress.'));
  content.append(button('Download lessons for Meko', () => {
    const lines = ['# Everyday English, Tamil and Telugu', ''];
    for (const t of topics) {
      lines.push('## ' + t.name, '');
      for (const [label, rows] of [['Words and phrases',t.words],['Sentences',t.sentences]]) {
        lines.push('### ' + label);
        for (const row of rows) lines.push('- ' + row.slice(0,3).join(' | ') + ' (' + row[3] + '; ' + row[4] + ')');
        lines.push('');
      }
    }
    const url = URL.createObjectURL(new Blob([lines.join('\n')], {type:'text/markdown;charset=utf-8'}));
    const link = document.createElement('a'); link.href = url; link.download = 'daily_usage_lessons.md';
    link.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }, undefined));
  const link = el('a','Open Meko Cloud'); link.href = 'https://cloud.mekodata.ai/';
  link.target = '_blank'; link.rel = 'noopener noreferrer';
  const p = el('p'); p.append(link); content.append(p);
}
function renderAudit() {
  content.append(el('h2','Decision audit'));
  const replayPanel = el('section', undefined, 'handoff');
  replayPanel.append(el('h3','Replay and resume · synthetic Meko checkpoint'),
    el('p','Load a saved Meko checkpoint and resume its remaining decisions in this browser. This demo does not write to Meko.'));
  const replayResult = el('div');
  replayPanel.append(button('Load checkpoint and resume', async () => {
    replayResult.replaceChildren(el('p','Loading checkpoint from Meko…','muted'));
    try {
      const job = await fetchMeko('/api/replay');
      if (job.next !== 'learning' || !job.planned || !job.assessment) throw Error();
      const missed = job.planned.map((r,i) => job.answers[i] !== r[job.target]);
      const score = missed.filter(m => !m).length;
      const active = new Set(job.history);
      for (let i=0; i<job.planned.length; i++) {
        const row = job.planned[i].slice(0,3);
        const encoded = '[' + row.map(v => JSON.stringify(v)).join(', ') + ']';
        const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(encoded));
        const key = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2,'0')).join('').slice(0,16);
        if (missed[i]) active.add(key); else active.delete(key);
      }
      replayResult.replaceChildren(el('p','Checkpoint restored · next step: ' + job.next,'notice'),
        el('p','Assessment replay · ' + score + '/' + job.planned.length +
          (score === job.assessment.score ? ' · matches saved result' : ' · differs from saved result')),
        el('p','Learning resumed · ' + active.size + ' items to review'),
        el('p','Save step simulated. No learner data was changed.','muted'));
    } catch {
      replayResult.replaceChildren(el('p','Checkpoint could not be loaded. Please retry.','notice'));
    }
  }), replayResult);
  content.append(replayPanel);
  content.append(el('p','Inspect 12 synthetic decisions produced by the tutor agents. Examples are retrieved live from the public Meko artifact.','muted'));
  const panel = el('div'); content.append(panel);
  async function load() {
    panel.replaceChildren(el('p','Loading Meko artifacts…','notice'));
    try {
      const traces = await fetchMeko('/api/traces');
      panel.replaceChildren();
      const label = el('label','Decision example'), picker = el('select');
      traces.forEach((trace,i) => { const option = el('option',trace.lesson + ' · ' + trace.direction); option.value = i; picker.append(option); });
      label.append(picker); panel.append(label);
      const detail = el('div'); panel.append(detail);
      function show() {
        const trace = traces[Number(picker.value)]; if (!trace) return;
        detail.replaceChildren(el('p','Decision ID · ' + trace.id,'muted'));
        for (const step of trace.steps) {
          const card = el('article',undefined,'card');
          card.append(el('h3',step.agent + ' · ' + step.action),el('p',step.reason)); detail.append(card);
        }
        detail.append(el('p','Planned items · ' + trace.planned_items.map(r => r[0]).join(', '),'muted'));
      }
      picker.addEventListener('change',show); show();
      const status = el('p','');
      panel.append(button('Download Meko audit report', async () => {
        try {
          const {report} = await fetchMeko('/api/report');
          const url = URL.createObjectURL(new Blob([report],{type:'text/markdown;charset=utf-8'}));
          const link = document.createElement('a'); link.href = url; link.download = 'language-tutor-audit.md'; link.click();
          setTimeout(() => URL.revokeObjectURL(url),1000);
        } catch { status.textContent = 'Report could not be downloaded. Try again.'; }
      }), status);
    } catch {
      panel.replaceChildren(el('p','Live Meko is unavailable. Please try again.','notice'),button('Retry',load));
    }
  }
  load();
}
function render() {
  byId('learnTab').setAttribute('aria-pressed', String(view === 'learn'));
  byId('practiceTab').setAttribute('aria-pressed', String(view === 'practice'));
  byId('mekoTab').setAttribute('aria-pressed', String(view === 'meko'));
  byId('auditTab').setAttribute('aria-pressed', String(view === 'audit'));
  content.replaceChildren();
  if (!topics.length) return;
  if (view === 'history') renderProgress(); else if (view === 'learn') renderLearn(); else if (view === 'practice') renderPractice(); else if (view === 'meko') renderMeko(); else renderAudit();
}
byId('learnTab').addEventListener('click', () => { view = 'learn'; render(); });
byId('practiceTab').addEventListener('click', () => { view = 'practice'; render(); });
byId('mekoTab').addEventListener('click', () => { view = 'meko'; render(); });
byId('auditTab').addEventListener('click', () => { view = 'audit'; render(); });
direction.addEventListener('change', render);
topic.addEventListener('change', () => { query = ''; render(); });
fetch('lessons.json').then(r => { if (!r.ok) throw Error(); return r.json(); }).then(data => {
  topics = data;
  topics.forEach(t => { const option = el('option',t.name); topic.append(option); });
  render();
}).catch(() => content.replaceChildren(el('p','Lessons could not be loaded. Please refresh the page.','notice')));
