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

async function artifact(env, hash) {
  if (!env.MEKO_API_KEY || !env.MEKO_DEMO_DATAPACK_ID ||
      !env.MEKO_DEMO_CONVERSATION_ID || !/^[a-f0-9]{64}$/.test(hash || '')) throw Error('Configuration missing');
  const init = await rpc(env, {jsonrpc:'2.0', id:1, method:'initialize',
    params:{protocolVersion:'2025-03-26', capabilities:{}, clientInfo:{name:'tutor-demo',version:'1.0'}}});
  const version = init.result.protocolVersion;
  await rpc(env, {jsonrpc:'2.0', method:'notifications/initialized'}, init.session, version);
  const call = await rpc(env, {jsonrpc:'2.0', id:2, method:'tools/call', params:{
    name:'artifact_get', arguments:{agent_id:'language-tutor-public-demo',
      datapack_id:env.MEKO_DEMO_DATAPACK_ID, conversation_id:env.MEKO_DEMO_CONVERSATION_ID,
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

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url), origin = request.headers.get('Origin');
    const headers = {'Content-Type':'application/json; charset=utf-8',
      'Access-Control-Allow-Origin':ORIGIN, 'Vary':'Origin', 'Cache-Control':'no-store'};
    if (origin && origin !== ORIGIN) return new Response('Forbidden', {status:403});
    if (request.method !== 'GET' || !['/api/traces','/api/report'].includes(url.pathname))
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
      const body = await artifact(env, isTrace ? env.MEKO_DEMO_TRACE_HASH : env.MEKO_DEMO_REPORT_HASH);
      const response = new Response(isTrace ? JSON.stringify(JSON.parse(body)) : JSON.stringify({report:body}),
        {headers:{...headers, 'Cache-Control':'public, max-age=60'}});
      if (cache && ctx?.waitUntil) ctx.waitUntil(cache.put(cacheKey, response.clone()).catch(() => {}));
      return response;
    } catch {
      return new Response(JSON.stringify({error:'Meko is temporarily unavailable'}), {status:503,headers});
    }
  }
};
