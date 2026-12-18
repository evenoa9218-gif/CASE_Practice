// ══════════════════════════════════════════════════════════════
// 홈 화면 위젯 — 공부 시간과 앱별 진도 요약 (2026-12-18)
//
//   POST /widget/ping          앱이 1분마다 보낸다(studylog.js). 본문 = text/plain JSON
//                              { token, items:[{ d:'2026-12-18', app:'MCQ', sec:61 }], notes?:{...} }
//                              표(토큰)를 본문에 실어 미리 묻기(preflight) 없이 가고, 창을 닫을 때(keepalive)도 간다.
//   GET  /widget/me            (로그인) { on, url, goal, dday }
//   POST /widget/me            (로그인) { on?, goal?, dday? } — 공개 켜기·끄기, 목표·시험일 맞추기
//   GET  /widget/<아이디>.json  누구나. 공개를 켠 사람만 요약을 준다(끄면 404).
//
// 공개 요약에 싣는 것: 앱별 공부 시간(오늘·7일), 선택형 오늘 푼 수·누적·정답률, 암기장 목표 회독 %·오늘 읽은 줄,
// 사례형·기록형 답안 수, 시험일. 싣지 않는 것: 실명, 답안·첨삭, 문항별 정오, 점수.
// ══════════════════════════════════════════════════════════════
import { sessionByToken, readNode, ID_RE, kstDay, acctCors } from './account.js';

const APPS = ['NOTES', 'MCQ', 'CASE', 'RECORD'];
const NAME = { NOTES: '암기장', MCQ: '선택형', CASE: '사례형', RECORD: '기록형' };
const SITE = 'https://evenoa9218-gif.github.io';
const LINK = { NOTES: SITE + '/Core_Notes/', MCQ: SITE + '/MCQ/', CASE: SITE + '/CASE_Practice/', RECORD: SITE + '/RECORD_Practice/' };
const HOME = SITE + '/';
const DDAY_DEFAULT = '2027-01-12';       // 허브 「오늘」 칸·암기장 EXAM_DATE 와 같은 날
const GOAL_DEFAULT = 100;
const DAY_MAX = 86400;                   // 한 사람·날·앱의 초 상한
const BACK_DAYS = 3;                     // 이보다 오래된 날짜로 온 초는 버린다(오프라인으로 쌓였다 늦게 온 것까지는 받는다)
const CACHE_SEC = 120;                   // 공개 요약을 이만큼 간직한다 — 위젯은 자주 부른다
const DAY_RE = /^\d{4}-\d{2}-\d{2}$/;

const addDay = (d, n) => new Date(Date.parse(d + 'T00:00:00Z') + n * 86400e3).toISOString().slice(0, 10);
const num = (n) => Number(n || 0).toLocaleString('ko-KR');
const parse = (s) => { try { return JSON.parse(s); } catch { return null; } };

export function durText(sec) {
  const m = Math.floor((sec || 0) / 60), h = Math.floor(m / 60), r = m % 60;
  return h ? h + '시간' + (r ? ' ' + r + '분' : '') : m + '분';
}

function json(body, status, headers) {
  return new Response(JSON.stringify(body), {
    status, headers: { 'Content-Type': 'application/json; charset=utf-8', ...headers },
  });
}
const PUBLIC_CORS = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET, OPTIONS' };

export function widgetUrl(origin, uid) {
  return origin + '/widget/' + encodeURIComponent(uid) + '.json';
}

export async function handleWidget(request, env, origin, origins, ctx) {
  const url = new URL(request.url);
  const path = url.pathname.replace(/\/+$/, '');
  const db = env.USAGE_DB;
  const priv = acctCors(origin, origins);

  // ── 누구나 읽는 요약 ──
  const m = path.match(/^\/widget\/([^/]+)\.json$/);
  if (m) {
    if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: PUBLIC_CORS });
    if (request.method !== 'GET' && request.method !== 'HEAD') return json({ error: 'GET만 받는다' }, 405, PUBLIC_CORS);
    let uid = '';
    try { uid = decodeURIComponent(m[1]); } catch { uid = ''; }
    if (!ID_RE.test(uid)) return json({ error: '없음' }, 404, PUBLIC_CORS);
    const cache = caches.default, key = new Request(url.origin + '/widget/' + encodeURIComponent(uid) + '.json');
    const hit = await cache.match(key);
    if (hit) return hit;
    if (env.WIDGET_LIMIT) {
      const { success } = await env.WIDGET_LIMIT.limit({ key: request.headers.get('CF-Connecting-IP') || 'unknown' });
      if (!success) return json({ error: '잠시 후 다시 시도해 주세요' }, 429, PUBLIC_CORS);
    }
    // 이용이 중지된(또는 지워진) 계정의 요약은 공개로 켜 두었어도 내보내지 않는다(2026-12-19)
    const w = await db.prepare(
      `SELECT w.pub, w.goal, w.dday, w.notes, w.t FROM widget w JOIN accounts a ON a.id = w.uid WHERE w.uid = ? AND a.status = 'active'`,
    ).bind(uid).first();
    if (!w || !w.pub) return json({ error: '없음' }, 404, { ...PUBLIC_CORS, 'Cache-Control': 'no-store' });
    const body = await summary(db, uid, w);
    const res = json(body, 200, { ...PUBLIC_CORS, 'Cache-Control': 'public, max-age=' + CACHE_SEC });
    ctx && ctx.waitUntil(cache.put(key, res.clone()));
    return res;
  }

  if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: priv });
  if (!origins.includes(origin)) return json({ error: '허용되지 않은 출처' }, 403, priv);

  // ── 앱이 보내는 이용시간 ──
  if (path === '/widget/ping') {
    if (request.method !== 'POST') return json({ error: 'POST만 받는다' }, 405, priv);
    let b = null;
    try { b = JSON.parse(await request.text()); } catch { b = null; }
    if (!b || typeof b !== 'object') return json({ error: '잘못된 요청 형식' }, 400, priv);
    const s = await sessionByToken(db, b.token);
    if (!s || s.status !== 'active') return json({ error: '로그인이 필요합니다' }, 401, priv);
    const today = kstDay(), oldest = addDay(today, -BACK_DAYS);
    const stmts = [];
    for (const it of Array.isArray(b.items) ? b.items.slice(0, 40) : []) {
      const d = it && it.d, app = it && it.app, sec = Math.round(Number(it && it.sec));
      if (typeof d !== 'string' || !DAY_RE.test(d) || d < oldest || d > addDay(today, 1)) continue;
      if (!APPS.includes(app) || !(sec > 0)) continue;
      stmts.push(db.prepare(
        `INSERT INTO studytime (uid, day, app, sec) VALUES (?, ?, ?, ?)
         ON CONFLICT(uid, day, app) DO UPDATE SET sec = MIN(studytime.sec + excluded.sec, ${DAY_MAX})`,
      ).bind(s.uid, d, app, Math.min(sec, DAY_MAX)));
    }
    const n = cleanNotes(b.notes);
    if (n) {
      stmts.push(db.prepare(
        `INSERT INTO widget (uid, notes, t) VALUES (?, ?, ?) ON CONFLICT(uid) DO UPDATE SET notes = excluded.notes, t = excluded.t`,
      ).bind(s.uid, JSON.stringify(n), Date.now()));
    }
    if (stmts.length) await db.batch(stmts);
    return json({ ok: true, n: stmts.length }, 200, priv);
  }

  // ── 내 위젯 설정 ──
  if (path === '/widget/me') {
    const tok = (request.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '').trim();
    const s = await sessionByToken(db, tok);
    if (!s || s.status !== 'active') return json({ error: '로그인이 필요합니다' }, 401, priv);
    const pubUrl = widgetUrl(url.origin, s.uid);
    if (request.method === 'GET') {
      const w = await db.prepare(`SELECT pub, goal, dday FROM widget WHERE uid = ?`).bind(s.uid).first();
      const t = await db.prepare(`SELECT COALESCE(SUM(sec), 0) AS sec FROM studytime WHERE uid = ? AND day = ?`).bind(s.uid, kstDay()).first();
      return json({ on: !!(w && w.pub), url: pubUrl, goal: (w && w.goal) || null, dday: (w && w.dday) || null, today: (t && t.sec) || 0 }, 200, priv);
    }
    if (request.method !== 'POST') return json({ error: 'GET·POST만 받는다' }, 405, priv);
    let b = null;
    try { b = await request.json(); } catch { b = null; }
    if (!b || typeof b !== 'object') return json({ error: '잘못된 요청 형식' }, 400, priv);
    const cur = (await db.prepare(`SELECT pub, goal, dday FROM widget WHERE uid = ?`).bind(s.uid).first()) || {};
    const pub = typeof b.on === 'boolean' ? (b.on ? 1 : 0) : (cur.pub || 0);
    const goal = Number.isInteger(b.goal) && b.goal >= 10 && b.goal <= 2000 ? b.goal : (cur.goal ?? null);
    const dday = typeof b.dday === 'string' && DAY_RE.test(b.dday) ? b.dday : (cur.dday ?? null);
    await db.prepare(
      `INSERT INTO widget (uid, pub, goal, dday, t) VALUES (?, ?, ?, ?, ?)
       ON CONFLICT(uid) DO UPDATE SET pub = excluded.pub, goal = excluded.goal, dday = excluded.dday, t = excluded.t`,
    ).bind(s.uid, pub, goal, dday, Date.now()).run();
    if (!pub && ctx) ctx.waitUntil(caches.default.delete(new Request(pubUrl)).catch(() => {}));   // 끄면 간직해 둔 것도 버린다
    return json({ on: !!pub, url: pubUrl, goal, dday }, 200, priv);
  }

  return json({ error: '없는 길' }, 404, priv);
}

// 암기장이 보낸 회독 요약 — 숫자만 받는다
function cleanNotes(n) {
  if (!n || typeof n !== 'object') return null;
  const int = (v, lo, hi) => (Number.isFinite(+v) ? Math.max(lo, Math.min(hi, Math.round(+v))) : null);
  const o = { goal: int(n.goal, 1, 9), pct: int(n.pct, 0, 100), today: int(n.today, 0, 1e7), quota: int(n.quota, 0, 1e7),
    d: typeof n.d === 'string' && DAY_RE.test(n.d) ? n.d : null };
  return o.goal == null || o.pct == null ? null : o;
}

// ═══ 요약 만들기 ═════════════════════════════════════

export async function summary(db, uid, w) {
  const today = kstDay(), from = addDay(today, -6);
  const [time, mcq, cr] = await Promise.all([timeOf(db, uid, today, from), mcqOf(db, uid, today), caseOf(db, uid, today)]);
  const goal = w.goal || GOAL_DEFAULT, dday = w.dday || DDAY_DEFAULT;
  const left = Math.round((Date.parse(dday + 'T00:00:00Z') - Date.parse(today + 'T00:00:00Z')) / 86400e3);
  const notes = parse(w.notes || 'null');
  const apps = [];

  // 암기장 — 진도는 그 기기에서 계산해 보낸 값이다. 오늘 읽은 줄은 보낸 날이 오늘일 때만 센다
  {
    const a = { id: 'NOTES', name: NAME.NOTES, url: LINK.NOTES, min: Math.floor((time.byApp.NOTES || 0) / 60) };
    if (notes) {
      const td = notes.d === today ? notes.today || 0 : 0;
      a.bar = { v: notes.pct, max: 100, label: '목표 ' + notes.goal + '회독' };
      a.line = '목표 ' + notes.goal + '회독 중 ' + notes.pct + '%' + (notes.quota ? ' · 오늘 ' + num(td) + '/' + num(notes.quota) + '줄' : '');
    } else a.line = '암기장을 한 번 열면 회독 진도가 여기 뜹니다';
    apps.push(a);
  }
  // 선택형
  {
    const a = { id: 'MCQ', name: NAME.MCQ, url: LINK.MCQ, min: Math.floor((time.byApp.MCQ || 0) / 60) };
    a.bar = { v: Math.min(mcq.today, goal), max: goal, label: '오늘 목표' };
    a.line = '오늘 ' + num(mcq.today) + '/' + num(goal) + '문제 · 누적 ' + num(mcq.answered) + '문제'
      + (mcq.graded ? ' · 정답률 ' + Math.round(mcq.correct / mcq.graded * 100) + '%' : '');
    apps.push(a);
  }
  // 사례형·기록형
  for (const id of ['CASE', 'RECORD']) {
    const c = cr[id];
    const a = { id, name: NAME[id], url: LINK[id], min: Math.floor((time.byApp[id] || 0) / 60) };
    a.line = c.n ? '답안 ' + num(c.n) + '개(' + num(c.exams) + '문제)' + (c.today ? ' · 오늘 ' + c.today + '개' : '') + ' · 마지막 ' + c.last.slice(5).replace('-', '.')
      : '아직 낸 답안이 없습니다';
    apps.push(a);
  }

  return {
    v: 1,
    updated: new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 19) + '+09:00',
    home: HOME,
    dday: { date: dday, left, text: left > 0 ? 'D-' + left : left === 0 ? 'D-DAY' : 'D+' + (-left) },
    time: {
      today: time.today, todayText: durText(time.today),
      week: time.week, weekText: durText(time.week),
      byApp: time.byApp,
      days: time.days,
    },
    apps,
  };
}

async function timeOf(db, uid, today, from) {
  const r = await db.prepare(`SELECT day, app, sec FROM studytime WHERE uid = ? AND day >= ? AND day <= ?`).bind(uid, from, today).all();
  const byDay = {}, byApp = { NOTES: 0, MCQ: 0, CASE: 0, RECORD: 0 };
  let week = 0;
  for (const x of r.results || []) {
    byDay[x.day] = (byDay[x.day] || 0) + x.sec;
    week += x.sec;
    if (x.day === today && x.app in byApp) byApp[x.app] += x.sec;
  }
  const days = [];
  for (let i = 6; i >= 0; i--) { const d = addDay(today, -i); days.push({ d, sec: byDay[d] || 0 }); }
  return { today: byDay[today] || 0, week, byApp, days };
}

// 선택형 — 허브 「오늘」「선택형 현황」(dashboard.js)과 같은 셈. 형사·공법 화면은 진도를 제 자리에 적고, 날짜 기록은 users/ 에만 있다
async function mcqOf(db, uid, today) {
  const [S, C, P] = await Promise.all(['users', 'criminal/users', 'public/users'].map((root) => readNode(db, root, uid, ['stats']).catch(() => null)));
  const mods = {};
  const take = (N, progOnly) => {
    if (!N || typeof N !== 'object') return;
    for (const mid of Object.keys(N)) {
      const M = N[mid]; if (!M || typeof M !== 'object') continue;
      const T = mods[mid] = mods[mid] || {};
      for (const k of Object.keys(M)) if (!progOnly || /^prog_\d+$/.test(k)) T[k] = M[k];
    }
  };
  take(S, false); take(C, true); take(P, true);
  let todayN = 0, answered = 0, correct = 0, wrong = 0;
  for (const M of Object.values(mods)) {
    const td = M.days && M.days[today];
    if (td && Array.isArray(td.a)) todayN += td.a.length;
    for (const r of [1, 2, 3, 4]) {
      const p = M['prog_' + r]; if (!p) continue;
      answered += (p.answered || []).length; correct += (p.correct || []).length; wrong += (p.wrong || []).length;
    }
  }
  return { today: todayN, answered, correct, graded: correct + wrong };
}

// 사례형·기록형 — case_users/<아이디>/records/<시각>. 본문(body)은 크므로 고르는 칸만 SQL 로 꺼낸다
async function caseOf(db, uid, today) {
  const out = { CASE: { n: 0, exams: 0, today: 0, last: '' }, RECORD: { n: 0, exams: 0, today: 0, last: '' } };
  const rows = (await db.prepare(
    `SELECT k, json_extract(v, '$.mode') AS mode, json_extract(v, '$.examId') AS exam FROM udata
     WHERE root = 'case_users' AND uid = ? AND k >= 'records/' AND k < 'records0'`,
  ).bind(uid).all()).results || [];
  const list = rows.map((x) => ({ at: x.k.slice(8), mode: x.mode, exam: x.exam }));
  // 옛 기록을 옮겨 온 사람은 records 가 한 줄(통짜)일 수 있다
  const whole = await db.prepare(`SELECT k, v FROM udata WHERE root = 'case_users' AND uid = ? AND k IN ('records', 'gone')`).bind(uid).all();
  let goneAll = {};
  for (const x of whole.results || []) {
    const v = parse(x.v);
    if (!v || typeof v !== 'object') continue;
    if (x.k === 'gone') goneAll = v;
    else for (const at of Object.keys(v)) if (v[at] && typeof v[at] === 'object') list.push({ at, mode: v[at].mode, exam: v[at].examId });
  }
  const goneRows = (await db.prepare(
    `SELECT k FROM udata WHERE root = 'case_users' AND uid = ? AND k >= 'gone/' AND k < 'gone0'`,
  ).bind(uid).all()).results || [];
  const gone = new Set([...Object.keys(goneAll), ...goneRows.map((x) => x.k.slice(5))]);
  const seen = new Set(), exams = { CASE: new Set(), RECORD: new Set() };
  for (const r of list) {
    if (!/^\d+$/.test(r.at) || gone.has(r.at) || seen.has(r.at)) continue;
    seen.add(r.at);
    const id = r.mode === 'case' ? 'CASE' : r.mode === 'record' ? 'RECORD' : null;
    if (!id) continue;
    const o = out[id], d = kstDay(Number(r.at));
    o.n++;
    if (r.exam) exams[id].add(String(r.exam));
    if (d === today) o.today++;
    if (d > o.last) o.last = d;
  }
  out.CASE.exams = exams.CASE.size; out.RECORD.exams = exams.RECORD.size;
  return out;
}
