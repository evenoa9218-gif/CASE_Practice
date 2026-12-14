/**
 * 법제처 국가법령정보 조회 창구 — GET /law?t=<도구>&a=<인자 JSON>
 *
 * 앱(GitHub Pages)은 법제처 MCP 서버(https://www.law.go.kr/lawmcp)를 브라우저에서 바로 부르지 않고 여기를 거친다.
 *   · MCP 는 JSON-RPC 위의 약속(initialize → tools/call, 답은 JSON 이거나 SSE)이라 앱마다 그걸 다 들고 다닐 이유가 없다.
 *   · 같은 조문·판례를 여러 사람이 여러 번 보므로 여기서 한 번 받아 간직(Cloudflare 캐시)하면 법제처 서버를 덜 두드린다.
 *   · 법제처 쪽 약속이 바뀌어도 이 파일만 고치면 된다. 앱은 { ok, data } 만 안다.
 *
 * 모델을 부르지 않으므로 돈이 들지 않는다. 그래도 아무나 두드리지 못하게 출처(앱 주소)와 분당 횟수를 본다.
 * 받는 도구는 아래 TOOLS 에 적힌 **읽기 전용 조회**뿐이다. 인자는 그대로 넘기되 크기와 꼴만 좁힌다.
 */

const MCP_URL = 'https://www.law.go.kr/lawmcp';
const PROTOCOL = '2025-06-18';

// 도구 이름 → 간직할 시간(초). 조문은 개정되면 바뀌므로 반나절, 판례 본문은 바뀌지 않으므로 길게, 검색은 새 판례가 올라오므로 짧게.
const H = 3600;
const TOOLS = {
  get_article: 12 * H, get_article_list: 12 * H, get_structure: 12 * H, get_law_info: 12 * H,
  get_law_as_of_date: 12 * H, compare_law_versions: 12 * H, get_upcoming_changes: 12 * H,
  get_three_tier_comparison: 12 * H, get_law_hierarchy: 12 * H, get_penalties: 12 * H, get_attached_form: 12 * H,
  search_law_name: 12 * H, search_articles_in_law: 12 * H, search_law_text: 12 * H, search_situation: 6 * H,
  explain_legal_term: 24 * H, verify_citations: 6 * H,
  get_precedent: 30 * 24 * H, search_precedent: 2 * H,
};
const MAX_ARGS = 2400;   // 인자 JSON 길이(글자). verify_citations 의 문장이 가장 길다.

let session = null;      // { id: Mcp-Session-Id | '' } — 이 실행 단위(isolate)가 살아 있는 동안 다시 쓴다
let nextId = 1;

function jsonRes(status, body, headers) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', ...headers } });
}

// 답이 JSON 한 덩어리일 수도, SSE(data: 줄)일 수도 있다. 우리 요청 id 의 답을 골라낸다.
async function readRpc(res, id) {
  const text = await res.text();
  const ct = res.headers.get('content-type') || '';
  const pick = (m) => m && typeof m === 'object' && (id == null || m.id === id) && ('result' in m || 'error' in m);
  if (!ct.includes('text/event-stream')) {
    try {
      const m = JSON.parse(text);
      if (Array.isArray(m)) return m.find(pick) || null;
      return pick(m) ? m : null;
    } catch { /* SSE 인데 머리글이 다르게 온 경우를 아래에서 본다 */ }
  }
  for (const block of text.split(/\r?\n\r?\n/)) {
    const data = block.split(/\r?\n/).filter((l) => l.startsWith('data:')).map((l) => l.slice(5).replace(/^ /, '')).join('\n');
    if (!data) continue;
    try { const m = JSON.parse(data); if (pick(m)) return m; } catch { /* 다음 덩어리 */ }
  }
  return null;
}

async function post(body, sid, fetcher) {
  const headers = {
    'Content-Type': 'application/json',
    'Accept': 'application/json, text/event-stream',
    'MCP-Protocol-Version': PROTOCOL,
    'User-Agent': 'law-study-app-relay/1.0',
  };
  if (sid) headers['Mcp-Session-Id'] = sid;
  return fetcher(MCP_URL, { method: 'POST', headers, body: JSON.stringify(body), signal: AbortSignal.timeout(25000) });
}

async function openSession(fetcher) {
  const id = nextId++;
  const res = await post({
    jsonrpc: '2.0', id, method: 'initialize',
    params: { protocolVersion: PROTOCOL, capabilities: {}, clientInfo: { name: 'law-study-app-relay', version: '1.0' } },
  }, null, fetcher);
  if (!res.ok) throw new Error('법제처 서버 연결 실패(' + res.status + ')');
  const sid = res.headers.get('mcp-session-id') || '';
  const msg = await readRpc(res, id);
  if (!msg || msg.error) throw new Error('법제처 서버 연결 실패(initialize)');
  // 약속상 알림을 보내야 도구를 부를 수 있다. 답은 202 이고 본문이 없다 — 실패해도 호출에서 드러나므로 여기서는 넘어간다.
  try { const r = await post({ jsonrpc: '2.0', method: 'notifications/initialized' }, sid, fetcher); await r.arrayBuffer(); } catch { /* 넘어감 */ }
  session = { id: sid };
  return session;
}

/** 도구 하나를 부른다 → { ok:true, data } | { ok:false, error }. 연결이 끊겼으면 한 번 다시 맺는다. */
export async function callLawTool(name, args, fetcher = fetch) {
  let lastErr = null;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const s = session || await openSession(fetcher);
      const id = nextId++;
      const res = await post({ jsonrpc: '2.0', id, method: 'tools/call', params: { name, arguments: args } }, s.id, fetcher);
      if (res.status === 400 || res.status === 401 || res.status === 404) {   // 세션이 만료됐거나 서버가 다시 떴다
        await res.arrayBuffer(); session = null; lastErr = new Error('법제처 서버 응답 ' + res.status); continue;
      }
      if (!res.ok) { await res.arrayBuffer(); throw new Error('법제처 서버 응답 ' + res.status); }
      const msg = await readRpc(res, id);
      if (!msg) throw new Error('법제처 서버의 답을 읽지 못했다');
      if (msg.error) {
        if (attempt === 0 && /session|initiali[sz]/i.test(String(msg.error.message || ''))) { session = null; lastErr = new Error(msg.error.message); continue; }
        return { ok: false, error: String(msg.error.message || '조회 실패') };
      }
      const text = ((msg.result && msg.result.content) || []).filter((c) => c && c.type === 'text').map((c) => c.text).join('\n');
      if (msg.result && msg.result.isError) return { ok: false, error: text || '조회 실패' };
      let data = msg.result && msg.result.structuredContent;
      if (data == null) { try { data = JSON.parse(text); } catch { data = text; } }
      return { ok: true, data };
    } catch (e) {
      lastErr = e; session = null;
      if (e && e.name === 'TimeoutError') break;
    }
  }
  throw lastErr || new Error('법제처 서버에 닿지 못했다');
}

function cleanArgs(raw) {
  if (raw == null || raw === '') return {};
  if (raw.length > MAX_ARGS) return null;
  let a;
  try { a = JSON.parse(raw); } catch { return null; }
  if (!a || typeof a !== 'object' || Array.isArray(a)) return null;
  const out = {};
  for (const k of Object.keys(a).sort()) {                       // 열쇠 순서를 맞춰 같은 조회가 같은 캐시 주소가 되게 한다
    if (!/^[a-z_]{1,24}$/.test(k)) return null;
    const v = a[k];
    if (typeof v === 'string') { if (v.trim()) out[k] = v.trim(); }
    else if (typeof v === 'number' && Number.isFinite(v)) out[k] = v;
    else if (typeof v === 'boolean') out[k] = v;
    else if (v != null) return null;
  }
  return out;
}

export async function handleLaw(request, env, ctx, origin, allowed, corsOf) {
  const cors = corsOf(origin, allowed);
  if (request.method !== 'GET') return jsonRes(405, { error: 'GET만 받는다' }, cors);
  if (!allowed.includes(origin)) return jsonRes(403, { error: '허용되지 않은 출처' }, cors);

  const url = new URL(request.url);
  const tool = url.searchParams.get('t') || '';
  if (!Object.prototype.hasOwnProperty.call(TOOLS, tool)) return jsonRes(400, { error: '알 수 없는 조회' }, cors);
  const args = cleanArgs(url.searchParams.get('a'));
  if (!args) return jsonRes(400, { error: '잘못된 조회 조건' }, cors);

  // 같은 조회는 간직해 둔 답을 내준다(출처와 무관한 주소를 열쇠로 쓴다).
  const key = new Request('https://law-cache.invalid/v1/' + tool + '?a=' + encodeURIComponent(JSON.stringify(args)));
  const cache = (typeof caches !== 'undefined' && caches.default) || null;
  if (cache) {
    const hit = await cache.match(key);
    if (hit) return new Response(hit.body, { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'private, max-age=600', 'X-Law-Cache': 'hit', ...cors } });
  }

  if (env.LAW_LIMIT) {
    const ip = request.headers.get('CF-Connecting-IP') || 'unknown';
    const { success } = await env.LAW_LIMIT.limit({ key: ip });
    if (!success) return jsonRes(429, { error: '조회가 너무 잦다. 잠시 후 다시 시도해 주세요' }, cors);
  }

  let out;
  try {
    out = await callLawTool(tool, args);
  } catch (e) {
    return jsonRes(502, { error: '법제처 서버에 닿지 못했습니다. 잠시 후 다시 시도해 주세요', detail: String((e && e.message) || e).slice(0, 200) }, cors);
  }
  const body = JSON.stringify({ ...out, at: new Date().toISOString() });
  // 찾지 못했다는 답(ok:false)도 짧게 간직한다 — 화면의 같은 인용을 여러 번 눌러도 서버를 다시 두드리지 않게.
  if (cache) {
    const ttl = out.ok ? TOOLS[tool] : 600;
    ctx.waitUntil(cache.put(key, new Response(body, { headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'public, max-age=' + ttl } })));
  }
  return new Response(body, { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'private, max-age=600', 'X-Law-Cache': 'miss', ...cors } });
}
