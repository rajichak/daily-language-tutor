const ORIGIN = 'https://daily-language-tutor-raji.diceddecor16.chatgpt.site';
const ENDPOINT = 'https://mcp.mekodata.ai/mcp';

async function rpc(env, message, session, version) {
  const headers = {
    'Authorization': 'Bearer ' + env.MEKO_API_KEY,
    'Content-Type': 'application/json',
    'Accept': 'application/json, text/event-stream'
  };
  if (session) headers['Mcp-Session-Id'] = session;
  if (version) headers['MCP-Protocol-Version'] = version;
  const response = await fetch(ENDPOINT, {
    method: 'POST', headers, body: JSON.stringify(message),
    signal: AbortSignal.timeout(20000)
  });
  if (!response.ok) throw Error('Meko request failed');
  const sid = response.headers.get('mcp-session-id') || session;
  if (message.id === undefined) return {session:sid};
  let body;
  if ((response.headers.get('content-type') || '').includes('text/event-stream')) {
    const reader = response.body.getReader(), decoder = new TextDecoder();
    let buffer = '';
    try {
      while (true) {
        const chunk = await reader.read();
        if (chunk.done) break;
        buffer += decoder.decode(chunk.value, {stream:true});
        let end;
        while ((end = buffer.indexOf('\n')) >= 0) {
          const line = buffer.slice(0,end).trim(); buffer = buffer.slice(end+1);
          if (line.startsWith('data:')) {
            const candidate = JSON.parse(line.slice(5).trim());
            if (candidate.id === message.id) { body = candidate; break; }
          }
        }
        if (body) break;
        if (buffer.length > 2000000) throw Error('Response too large');
      }
    } finally { await reader.cancel(); }
  } else body = await response.json();
  if (!body || body.error) throw Error('Meko protocol error');
  return {result:body.result, session:sid};
}

async function artifact(env, hash, kind = 'demo') {
  const conversation = kind === 'replay' ? env.MEKO_DEMO_REPLAY_CONVERSATION_ID :
    kind === 'verified' ? env.MEKO_DEMO_VERIFIED_CONVERSATION_ID : env.MEKO_DEMO_CONVERSATION_ID;
  if (!env.MEKO_API_KEY || !env.MEKO_DEMO_DATAPACK_ID ||
      !conversation || !/^[a-f0-9]{64}$/.test(hash || '')) throw Error('Configuration missing');
  const init = await rpc(env, {jsonrpc:'2.0', id:1, method:'initialize',
    params:{protocolVersion:'2025-03-26', capabilities:{}, clientInfo:{name:'tutor-demo',version:'1.0'}}});
  const version = init.result.protocolVersion;
  await rpc(env, {jsonrpc:'2.0', method:'notifications/initialized'}, init.session, version);
  const call = await rpc(env, {jsonrpc:'2.0', id:2, method:'tools/call', params:{
    name:'artifact_get', arguments:{agent_id:kind === 'demo' ? 'language-tutor-public-demo' : 'language-tutor',
      datapack_id:env.MEKO_DEMO_DATAPACK_ID, conversation_id:conversation,
      content_hash:hash}
  }}, init.session, version);
  if (call.result?.isError) throw Error('Meko tool error');
  const payload = JSON.parse(call.result.content.find(c => c.type === 'text').text);
  if (payload.error || payload.content_hash !== hash || !payload.content_base64) throw Error('Invalid artifact');
  const bytes = Uint8Array.from(atob(payload.content_base64), c => c.charCodeAt(0));
  if (bytes.length > 1000000) throw Error('Artifact too large');
  const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)),
    b => b.toString(16).padStart(2,'0')).join('');
  if (digest !== hash) throw Error('Artifact hash mismatch');
  return new TextDecoder().decode(bytes);
}


// Only fixed-choice, numeric lesson events can cross this boundary.
const limits = new Map();
function allowed(key, max) {
  const minute = Math.floor(Date.now()/60000);
  if (limits.get('minute') !== minute) { limits.clear(); limits.set('minute',minute); }
  const n = (limits.get(key)||0)+1;
  limits.set(key,n);
  return n <= max;
}
function validRound(r) {
  const valid = a => Array.isArray(a) && a.length <= 12 && new Set(a).size === a.length &&
    a.every(n => Number.isInteger(n) && n>=0 && n<12);
  return r && /^[a-f0-9]{32}$/.test(String(r.id)) && typeof r.id==='string' &&
    Number.isSafeInteger(r.at) && r.at>0 && r.at<=Date.now()+300000 &&
    valid(r.order) && r.order.length>=1 && r.order.length<=10 && valid(r.before) &&
    valid(r.missed) && r.missed.every(n=>r.order.includes(n));
}
async function rounds(request,env,headers) {
  const reply=(body,status=200)=>new Response(JSON.stringify(body),{status,headers});
  if(request.headers.get('Origin')!==ORIGIN) return reply({},403);
  headers={...headers,'Access-Control-Allow-Headers':'Content-Type','Access-Control-Allow-Methods':'POST, OPTIONS'};
  if(request.method==='OPTIONS') return new Response(null,{status:204,headers});
  if(request.method!=='POST'||request.headers.get('Content-Type')!=='application/json')return reply({},400);
  if(!request.body || Number(request.headers.get('content-length'))>1500)return reply({},413);
  let input;
  try {
    const reader=request.body.getReader();let bytes=0,body='';
    while(true){const {value,done}=await reader.read();if(done)break;
      if((bytes+=value.length)>1500){await reader.cancel();return reply({},413);}
      body+=new TextDecoder().decode(value);}
    input=JSON.parse(body);
  }catch{return reply({},400);}
  const {key,scope,round}=input||{};
  if(typeof key!=='string'||!/^[a-f0-9]{64}$/.test(key)||typeof scope!=='string'||
    !/^[0-3]:(?:[0-9]|[12][0-9]|3[0-5]):(words|sentences)$/.test(scope)||
    (round!==undefined&&!validRound(round)))return reply({},400);
  if(!allowed('global',100)||!allowed('ip:'+request.headers.get('CF-Connecting-IP'),24))return reply({},429);
  const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(key+':'+scope));
  const owner=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
  const prefix='TutorRoundV1 '+owner+' ';
  const clean=r=>({id:r.id,at:r.at,order:r.order,missed:r.missed,before:r.before});
  try {
    if(!env.MEKO_ROUNDS_PACK||!env.MEKO_ROUNDS_CONVERSATION||!env.MEKO_API_KEY)throw Error();
    const init=await rpc(env,{jsonrpc:'2.0',id:1,method:'initialize',params:{protocolVersion:'2025-03-26',capabilities:{},clientInfo:{name:'tutor-rounds',version:'1.0'}}});
    const version=init.result.protocolVersion;
    await rpc(env,{jsonrpc:'2.0',method:'notifications/initialized'},init.session,version);
    const args={agent_id:'tutor-public-rounds',datapack_id:env.MEKO_ROUNDS_PACK,conversation_id:env.MEKO_ROUNDS_CONVERSATION};
    if(round)args.text=prefix+JSON.stringify(clean(round));
    else Object.assign(args,{query:prefix.trim(),limit:50});
    const call=await rpc(env,{jsonrpc:'2.0',id:2,method:'tools/call',params:{name:round?'memory_add':'memory_search',arguments:args}},init.session,version);
    if(call.result?.isError)throw Error();
    const data=JSON.parse(call.result.content.find(c=>c.type==='text').text);
    if(!data||data.error||data.success===false)throw Error();
    if(round)return reply({accepted:true});
    const hits=data.data?.results??data.results??data;
    if(!Array.isArray(hits))throw Error();
    const list=new Map();
    for(const hit of hits){
      const text=hit.memory||hit.text||hit.data;
      if(typeof text!=='string'||!text.startsWith(prefix))continue;
      try{const r=JSON.parse(text.slice(prefix.length));if(validRound(r))list.set(r.id,clean(r));}catch{}
    }
    return reply({rounds:[...list.values()].sort((a,b)=>a.at-b.at).slice(-20)});
  }catch{return reply({error:'Meko unavailable'},503);}
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url), origin = request.headers.get('Origin');
    const headers = {'Content-Type':'application/json; charset=utf-8',
      'Access-Control-Allow-Origin':ORIGIN, 'Vary':'Origin', 'Cache-Control':'no-store'};
    if (origin && origin !== ORIGIN) return new Response('Forbidden', {status:403});
    if (url.pathname === '/api/rounds') return rounds(request,env,headers);
    if (request.method !== 'GET' || !['/api/traces','/api/report','/api/replay'].includes(url.pathname))
      return new Response(JSON.stringify({error:'Not found'}), {status:404,headers});
    try {
      const cacheKey = new Request(url.origin + url.pathname);
      let cache;
      try {
        cache = typeof caches !== 'undefined' ? caches.default : null;
        const cached = cache && await cache.match(cacheKey);
        if (cached) return cached;
      } catch { cache = null; }
      const isTrace = url.pathname === '/api/traces';
      const replay = url.pathname === '/api/replay';
      const kind = replay ? 'replay' : isTrace ? 'demo' : 'verified';
      const hash = replay ? env.MEKO_DEMO_REPLAY_HASH : isTrace ? env.MEKO_DEMO_TRACE_HASH : env.MEKO_DEMO_VERIFIED_REPORT_HASH;
      const body = await artifact(env, hash, kind);
      const response = new Response((isTrace || replay) ? JSON.stringify(JSON.parse(body)) : JSON.stringify({report:body}),
        {headers:{...headers, 'Cache-Control':'public, max-age=60'}});
      if (cache && ctx?.waitUntil) ctx.waitUntil(cache.put(cacheKey, response.clone()).catch(() => {}));
      return response;
    } catch {
      return new Response(JSON.stringify({error:'Meko is temporarily unavailable'}), {status:503,headers});
    }
  }
};
