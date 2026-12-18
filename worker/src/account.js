// ═══════════════════════════════════════════════════════════
// 계정과 이용자 기록 (2026-12-07)
//
//   POST /auth/signup    { id, pw, name, agree }   가입
//   POST /auth/login     { id, pw }                로그인 → 표(token)
//   GET  /auth/me                                  내 표가 아직 살아 있는지
//   POST /auth/logout
//   POST /auth/password  { old, pw }               비밀번호 바꾸기
//   GET·PUT·PATCH·DELETE /db/<길>.json             기록 읽고 쓰기(Firebase REST 와 같은 모양)
//
// 전에는 다섯 앱이 암호 없는 Firebase 를 직접 불렀다 — 아이디만 알면 남의 답안까지 읽혔다.
// 이제 기록은 D1(udata)에 있고, 로그인해서 받은 표가 있어야 **자기 것만** 읽고 쓴다.
// 앱 코드는 그대로다: 허브의 /auth.js 가 옛 Firebase 주소로 가는 요청을 이 창구로 돌린다.
//
// 관리자 화면(이용자 목록·기록 보기·승인·중지)은 의견함 창구(/feedback?view=users …)에 붙어 있고
// 관리자 열쇠가 있어야 열린다 — 아래 admin* 함수가 그 일을 한다.
// ═══════════════════════════════════════════════════════════

const ROOTS2 = ['criminal/users', 'public/users'];          // 선택형 형사법·공법
const ROOTS1 = ['users', 'notes_users', 'case_users'];      // 선택형 민사법 · 암기장 · 사례형·기록형
const SHARED = ['edits', 'feedbacks'];                      // 선택형 문항 고침(모두가 함께 본다) · 옛 문항별 의견
const APPS = ['HUB', 'MCQ', 'CASE', 'RECORD', 'NOTES'];
export const ID_RE = /^[A-Za-z0-9가-힣_-]{2,20}$/;                 // 앱들이 길에 넣을 때 바꾸는 글자(. # $ [ ] /)는 처음부터 안 받는다
const MAX_ROW = 1800000;                                    // D1 한 줄 2MB 한도 아래
const MAX_DEPTH = 30;
const PBKDF2_ROUNDS = 100000;                               // Workers 가 받아 주는 최대
const SIGNUP_DAILY = 50;                                    // 하루 가입 수가 이보다 많으면 도배로 보고 닫는다
const enc = new TextEncoder();

// ── 응답 ─────────────────────────────────────────────
export function acctCors(origin, origins) {
  return {
    'Access-Control-Allow-Origin': origins.includes(origin) ? origin : origins[0],
    'Access-Control-Allow-Methods': 'GET, POST, PUT, PATCH, DELETE, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type, Authorization, X-App',
    'Access-Control-Max-Age': '86400',
    'Vary': 'Origin',
  };
}
function out(body, status, origin, origins) {
  return new Response(typeof body === 'string' ? body : JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...acctCors(origin, origins) },
  });
}

// ── 암호 ─────────────────────────────────────────────
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
const unhex = (s) => new Uint8Array((s.match(/../g) || []).map((h) => parseInt(h, 16)));
async function sha256(s) { return hex(await crypto.subtle.digest('SHA-256', enc.encode(s))); }

export async function hashPw(pw, saltHex) {
  const salt = saltHex ? unhex(saltHex) : crypto.getRandomValues(new Uint8Array(16));
  const key = await crypto.subtle.importKey('raw', enc.encode(pw), 'PBKDF2', false, ['deriveBits']);
  const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations: PBKDF2_ROUNDS }, key, 256);
  return { salt: hex(salt), hash: hex(bits) };
}
function sameStr(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}
const pwOk = (pw) => typeof pw === 'string' && pw.length >= 4 && pw.length <= 72;
export const kstDay = (t = Date.now()) => new Date(t + 9 * 3600e3).toISOString().slice(0, 10);

async function newSession(db, uid, request) {
  const token = hex(crypto.getRandomValues(new Uint8Array(32)));
  await db.prepare(`INSERT INTO sessions (th, uid, seen, ua) VALUES (?, ?, datetime('now'), ?)`)
    .bind(await sha256(token), uid, (request.headers.get('User-Agent') || '').slice(0, 300) || null).run();
  return token;
}
const bearer = (request) => (request.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '').trim();

async function sessionOf(request, db) {
  return sessionByToken(db, bearer(request));
}
// 표(토큰)를 머리글이 아니라 본문으로 받는 창구도 있다 — 위젯 이용시간 보내기(widget.js)
export async function sessionByToken(db, tok) {
  if (typeof tok !== 'string' || !/^[0-9a-f]{64}$/.test(tok)) return null;
  const th = await sha256(tok);
  const r = await db.prepare(
    `SELECT s.th, s.uid, a.name, a.status, a.admin, a.last_seen FROM sessions s JOIN accounts a ON a.id = s.uid WHERE s.th = ?`,
  ).bind(th).first();
  return r || null;
}

// 의견함·관리실(/feedback 의 관리자 쪽)도 공통 로그인으로 열 수 있게 — 관리자 권한이 있는 활성 계정이면 참.
// 폰 홈 화면의 관리실은 사파리와 저장소가 따로라, 열쇠를 다시 넣지 않고 아이디·비밀번호로 들어오게 한다(2026-12-09).
export async function isAdminSession(request, db) {
  const s = await sessionOf(request, db).catch(() => null);
  return !!(s && s.status === 'active' && s.admin);
}

// ═══ 가입·로그인 ═════════════════════════════════════
export async function handleAuth(request, env, origin, origins, ctx, notify) {
  const fail = (status, error, extra) => out({ error, ...(extra || {}) }, status, origin, origins);
  if (!origins.includes(origin)) return fail(403, '허용되지 않은 출처');
  const db = env.USAGE_DB;
  if (!db) return fail(500, '계정을 저장할 곳이 설정되지 않았다');
  const path = new URL(request.url).pathname.replace(/\/+$/, '');
  const ip = request.headers.get('CF-Connecting-IP') || 'unknown';

  try {
    if (path === '/auth/me' && request.method === 'GET') {
      const s = await sessionOf(request, db);
      if (!s) return fail(401, '다시 로그인해 주세요');
      if (s.status !== 'active') return fail(403, s.status === 'pending' ? '관리자 승인을 기다리고 있습니다' : '이용이 중지된 계정입니다', { code: s.status });
      ctx.waitUntil(touch(db, s));
      return out({ uid: s.uid, name: s.name, admin: !!s.admin }, 200, origin, origins);
    }
    if (request.method !== 'POST') return fail(405, '지원하지 않는 방식');

    if (path === '/auth/logout') {
      const tok = bearer(request);
      if (/^[0-9a-f]{64}$/.test(tok)) await db.prepare(`DELETE FROM sessions WHERE th = ?`).bind(await sha256(tok)).run();
      return out({ ok: true }, 200, origin, origins);
    }

    // 아래는 비밀번호를 다루는 창구 — 마구 찍어 보는 것을 늦춘다
    if (env.GRADE_LIMIT) {
      const { success } = await env.GRADE_LIMIT.limit({ key: `au:${ip}` });
      if (!success) return fail(429, '잠시 후 다시 시도해 주세요');
    }
    let b;
    try { b = await request.json(); } catch { return fail(400, '잘못된 요청 형식'); }

    if (path === '/auth/signup') {
      const id = typeof b?.id === 'string' ? b.id.trim() : '';
      const name = typeof b?.name === 'string' ? b.name.trim().replace(/\s+/g, ' ') : '';
      if (!ID_RE.test(id)) return fail(400, '아이디는 한글·영문·숫자·_·- 로 2~20자여야 합니다');
      if (!pwOk(b?.pw)) return fail(400, '비밀번호는 4자 이상이어야 합니다');
      if (name.length < 2 || name.length > 20) return fail(400, '실명을 적어 주세요');
      if (b?.agree !== true) return fail(400, '개인정보 수집·이용에 동의해 주세요');
      const today = await db.prepare(`SELECT count(*) AS n FROM accounts WHERE created >= date('now')`).first();
      if (Number(today?.n || 0) >= SIGNUP_DAILY) return fail(429, '오늘은 가입을 더 받지 못합니다. 내일 다시 시도해 주세요');
      if (await db.prepare(`SELECT 1 AS x FROM accounts WHERE id = ?`).bind(id).first()) return fail(409, '이미 있는 아이디입니다');
      // 새 가입은 모두 「승인 대기」로 들어온다 — 관리자가 관리실 「이용자」에서 승인해야 로그인된다(2026-12-19 승인제로 되돌림).
      // 가입 전부터 그 아이디로 쌓인 기록이 있으면 표시(legacy)해 두어 관리자가 본인인지 보고 승인한다.
      const legacy = !!(await db.prepare(`SELECT 1 AS x FROM udata WHERE uid = ? LIMIT 1`).bind(id).first());
      const { salt, hash } = await hashPw(b.pw);
      const status = 'pending';
      await db.prepare(`INSERT INTO accounts (id, name, salt, hash, status, legacy) VALUES (?, ?, ?, ?, ?, ?)`)
        .bind(id, name, salt, hash, status, legacy ? 1 : 0).run();
      if (notify) {
        ctx.waitUntil(notify({
          id: null, app: 'HUB', kind: '가입',
          text: legacy
            ? `가입 승인 요청(옛 아이디 이어받음): ${id} (${name}) — 본인이 맞으면 관리실 「이용자」에서 승인해 주세요.`
            : `가입 승인 요청: ${id} (${name}) — 관리실 「이용자」에서 승인해 주세요.`,
        }).catch(() => {}));
      }
      // 표(token)를 주지 않는다 — 승인 전에는 아무것도 읽고 쓰지 못한다
      return out({ uid: id, pending: true, legacy }, 200, origin, origins);
    }

    if (path === '/auth/login') {
      const id = typeof b?.id === 'string' ? b.id.trim() : '';
      const wrong = () => fail(401, '아이디 또는 비밀번호가 맞지 않습니다');
      if (!ID_RE.test(id) || typeof b?.pw !== 'string') return wrong();
      const a = await db.prepare(`SELECT id, name, salt, hash, status, admin, fails, lock_until FROM accounts WHERE id = ?`).bind(id).first();
      if (!a) {
        // 가입 전 아이디로 쓰던 사람이 「틀렸다」만 보고 헤매지 않게 알려 준다
        const old = await db.prepare(`SELECT 1 AS x FROM udata WHERE uid = ? LIMIT 1`).bind(id).first();
        return old ? fail(401, '이 아이디는 아직 가입 전입니다. 「가입」에서 같은 아이디로 가입하면 기록이 이어집니다', { code: 'legacy' }) : wrong();
      }
      if (a.lock_until > Date.now()) return fail(429, '여러 번 틀려 잠시 잠겼습니다. 10분 뒤 다시 시도해 주세요');
      const { hash } = await hashPw(b.pw, a.salt);
      if (!sameStr(hash, a.hash)) {
        const fails = a.fails + 1;
        await db.prepare(`UPDATE accounts SET fails = ?, lock_until = ? WHERE id = ?`)
          .bind(fails >= 5 ? 0 : fails, fails >= 5 ? Date.now() + 600e3 : 0, id).run();
        return wrong();
      }
      if (a.status === 'pending') return fail(403, '관리자 승인을 기다리고 있습니다', { code: 'pending' });
      if (a.status !== 'active') return fail(403, '이용이 중지된 계정입니다', { code: 'blocked' });
      const token = await newSession(db, id, request);
      ctx.waitUntil(db.batch([
        db.prepare(`UPDATE accounts SET fails = 0, lock_until = 0, last_seen = datetime('now') WHERE id = ?`).bind(id),
        db.prepare(`DELETE FROM sessions WHERE seen < datetime('now', '-180 days')`),   // 오래 안 쓴 표 치우기
      ]));
      return out({ uid: a.id, name: a.name, admin: !!a.admin, token }, 200, origin, origins);
    }

    if (path === '/auth/password') {
      const s = await sessionOf(request, db);
      if (!s || s.status !== 'active') return fail(401, '다시 로그인해 주세요');
      if (!pwOk(b?.pw)) return fail(400, '새 비밀번호는 4자 이상이어야 합니다');
      const a = await db.prepare(`SELECT salt, hash FROM accounts WHERE id = ?`).bind(s.uid).first();
      const { hash: oldHash } = await hashPw(typeof b?.old === 'string' ? b.old : '', a.salt);
      if (!sameStr(oldHash, a.hash)) return fail(401, '지금 비밀번호가 맞지 않습니다');
      const { salt, hash } = await hashPw(b.pw);
      await db.batch([
        db.prepare(`UPDATE accounts SET salt = ?, hash = ? WHERE id = ?`).bind(salt, hash, s.uid),
        db.prepare(`DELETE FROM sessions WHERE uid = ? AND th <> ?`).bind(s.uid, s.th),   // 다른 기기는 다시 로그인
      ]);
      return out({ ok: true }, 200, origin, origins);
    }
    return fail(404, '없는 창구');
  } catch (e) {
    console.error('auth failed', e?.message);
    return fail(500, '처리하지 못했습니다. 잠시 후 다시 시도해 주세요');
  }
}

// 마지막 접속 시각 — 요청마다 쓰지 않고 5분에 한 번
async function touch(db, s) {
  const last = s.last_seen ? Date.parse(s.last_seen.replace(' ', 'T') + 'Z') : 0;
  if (Date.now() - last < 300e3) return;
  await db.batch([
    db.prepare(`UPDATE accounts SET last_seen = datetime('now') WHERE id = ?`).bind(s.uid),
    db.prepare(`UPDATE sessions SET seen = datetime('now') WHERE th = ?`).bind(s.th),
  ]).catch(() => {});
}

// ═══ 기록 나무 ═══════════════════════════════════════
// 길(k)마다 한 줄. 어느 줄의 k 도 다른 줄 k 의 앞머리가 아니다 — 그래서 한 자리는
//   ① 꼭 그 줄이 있거나 ② 윗줄(조상) 안에 들어 있거나 ③ 아랫줄들을 모아야 나오거나, 셋 중 하나다.
// 앱이 쓴 자리 그대로 한 줄로 둔다(선택형 stats/<모듈>/prog_1, 사례형 records/<시각> …).

const okSeg = (s) => typeof s === 'string' && s !== '' && s.length <= 200 && s !== '__proto__' && !/[\u0000-\u001f/]/.test(s);
const segsOf = (k) => (k ? k.split('/') : []);
const isIdx = (s) => /^(0|[1-9]\d*)$/.test(s);
const parse = (s) => { try { return JSON.parse(s); } catch { return null; } };

export function parseDbPath(pathname) {
  const p = pathname.replace(/^\/db\/?/, '').replace(/\.json$/, '').replace(/\/+$/, '');
  const segs = p ? p.split('/').map((s) => { try { return decodeURIComponent(s); } catch { return ''; } }) : [];
  if (!segs.length || segs.length > MAX_DEPTH || !segs.every(okSeg)) return null;
  const two = segs.slice(0, 2).join('/');
  if (ROOTS2.includes(two)) return { root: two, shared: false, uid: segs[2] ?? null, segs: segs.slice(3) };
  if (ROOTS1.includes(segs[0])) return { root: segs[0], shared: false, uid: segs[1] ?? null, segs: segs.slice(2) };
  if (SHARED.includes(segs[0])) return { root: segs[0], shared: true, uid: '', segs: segs.slice(1) };
  return null;
}

function getIn(node, segs) {
  let o = node;
  for (const s of segs) {
    if (o === null || typeof o !== 'object') return null;
    if (Array.isArray(o)) { if (!isIdx(s)) return null; o = o[Number(s)]; }
    else o = Object.prototype.hasOwnProperty.call(o, s) ? o[s] : undefined;
    if (o === undefined) return null;
  }
  return o ?? null;
}
function setIn(node, segs, val) {
  if (!segs.length) return val;
  const [h, ...rest] = segs;
  let cur = node !== null && typeof node === 'object' ? node : {};
  if (Array.isArray(cur) && !isIdx(h)) cur = { ...cur };      // 배열에 글자 열쇠가 오면 객체로 바꾼다
  const had = Array.isArray(cur) ? cur[Number(h)] : (Object.prototype.hasOwnProperty.call(cur, h) ? cur[h] : undefined);
  const child = setIn(had, rest, val);
  if (child === null || child === undefined) { if (Array.isArray(cur)) cur[Number(h)] = null; else delete cur[h]; }
  else if (Array.isArray(cur)) cur[Number(h)] = child;
  else cur[h] = child;
  return cur;
}
// Firebase 처럼 null·빈 객체·빈 배열은 「없음」이다
function clean(v) {
  if (v === null || v === undefined) return undefined;
  if (Array.isArray(v)) return v.length ? v : undefined;
  if (typeof v === 'object') {
    const o = {}; let n = 0;
    for (const k of Object.keys(v)) {
      if (k === '__proto__') continue;
      const c = clean(v[k]);
      if (c !== undefined) { o[k] = c; n++; }
    }
    return n ? o : undefined;
  }
  return v;
}

class TooBig extends Error {}
// 한 줄로 넣되, 맨 위 통짜이거나 너무 크면 한 단씩 쪼갠다
function split(val, segs, rows) {
  if (val === undefined) return;
  const s = JSON.stringify(val);
  const size = s.length * 3 > MAX_ROW ? enc.encode(s).length : 0;      // 글자 수로 넉넉하면 바이트는 안 센다
  if (val && typeof val === 'object' && !Array.isArray(val) && (segs.length === 0 || size > MAX_ROW)) {
    const ks = Object.keys(val);
    if (ks.every(okSeg)) { for (const c of ks) split(val[c], [...segs, c], rows); return; }
  }
  if (size > MAX_ROW) throw new TooBig();
  rows.push([segs.join('/'), s]);
}

const under = (k) => [k + '/', k + '0'];       // '/' 다음 글자가 '0' — k 아래 줄만 잡는 구간

async function descendants(db, root, uid, k) {
  const r = k === ''
    ? await db.prepare(`SELECT k, v FROM udata WHERE root = ? AND uid = ? ORDER BY k`).bind(root, uid).all()
    : await db.prepare(`SELECT k, v FROM udata WHERE root = ? AND uid = ? AND k >= ? AND k < ? ORDER BY k`).bind(root, uid, ...under(k)).all();
  return r.results || [];
}
async function ancestorOrSelf(db, root, uid, segs, self) {
  const keys = self ? [segs.join('/')] : [];
  for (let i = 0; i < segs.length; i++) keys.push(segs.slice(0, i).join('/'));
  if (!keys.length) return [];
  const r = await db.prepare(`SELECT k, v FROM udata WHERE root = ? AND uid = ? AND k IN (${keys.map(() => '?').join(',')})`)
    .bind(root, uid, ...keys).all();
  return r.results || [];
}

export async function readNode(db, root, uid, segs) {
  const k = segs.join('/');
  const up = await ancestorOrSelf(db, root, uid, segs, true);
  if (up.length) {
    const row = up[0];
    return row.k === k ? parse(row.v) : getIn(parse(row.v), segs.slice(segsOf(row.k).length));
  }
  const rows = await descendants(db, root, uid, k);
  if (!rows.length) return null;
  let o = {};
  for (const r of rows) o = setIn(o, segsOf(r.k).slice(segs.length), parse(r.v));
  return o;
}

export async function writeNode(db, root, uid, segs, value) {
  let base = segs, val = clean(value);
  const anc = (await ancestorOrSelf(db, root, uid, segs, false))[0];
  if (anc) {                                   // 윗줄 안에 든 자리 — 윗줄을 고쳐 다시 넣는다
    base = segsOf(anc.k);
    val = clean(setIn(parse(anc.v), segs.slice(base.length), val ?? null));
  }
  const bk = base.join('/'), now = Date.now();
  const rows = [];
  split(val, base, rows);
  const stmts = [bk === ''
    ? db.prepare(`DELETE FROM udata WHERE root = ? AND uid = ?`).bind(root, uid)
    : db.prepare(`DELETE FROM udata WHERE root = ? AND uid = ? AND (k = ? OR (k >= ? AND k < ?))`).bind(root, uid, bk, ...under(bk))];
  for (const [rk, rv] of rows) {
    stmts.push(db.prepare(`INSERT OR REPLACE INTO udata (root, uid, k, v, t) VALUES (?, ?, ?, ?, ?)`).bind(root, uid, rk, rv, now));
  }
  for (let i = 0; i < stmts.length; i += 50) await db.batch(stmts.slice(i, i + 50));
}

// 한 뿌리의 모든 사람 — 선택형 관리자 탭이 users 를 통째로 읽는다(관리자 계정만)
async function readRoot(db, root) {
  const r = await db.prepare(`SELECT uid, k, v FROM udata WHERE root = ? ORDER BY uid, k`).bind(root).all();
  const all = {};
  for (const row of r.results || []) {
    if (row.uid === '__proto__') continue;
    all[row.uid] = setIn(Object.prototype.hasOwnProperty.call(all, row.uid) ? all[row.uid] : {}, segsOf(row.k), parse(row.v));
  }
  return Object.keys(all).length ? all : null;
}

export async function handleDb(request, env, origin, origins, ctx) {
  const fail = (status, error) => out({ error }, status, origin, origins);
  if (!origins.includes(origin)) return fail(403, '허용되지 않은 출처');
  const db = env.USAGE_DB;
  if (!db) return fail(500, '기록을 저장할 곳이 설정되지 않았다');
  const m = request.method;
  if (!['GET', 'PUT', 'PATCH', 'DELETE'].includes(m)) return fail(405, '지원하지 않는 방식');
  try {
    const s = await sessionOf(request, db);
    if (!s) return fail(401, '다시 로그인해 주세요');
    if (s.status !== 'active') return fail(403, '이용할 수 없는 계정입니다');
    const p = parseDbPath(new URL(request.url).pathname);
    if (!p) return fail(404, '없는 자리');
    const write = m !== 'GET';

    if (p.shared) {
      // 함께 쓰는 자리: 문항 고침은 누구나 읽고 쓴다(전과 같다). 통째로 갈아엎는 것과 옛 의견 읽기는 관리자만.
      if (write && p.segs.length < 2 && !s.admin) return fail(403, '권한이 없습니다');
      if (!write && p.root === 'feedbacks' && !s.admin) return fail(403, '권한이 없습니다');
    } else if (p.uid === null) {
      if (!s.admin || write) return fail(403, '권한이 없습니다');
      return out(JSON.stringify(await readRoot(db, p.root)), 200, origin, origins);
    } else if (p.uid !== s.uid && !s.admin) {
      return fail(403, '자기 기록만 읽고 쓸 수 있습니다');
    }

    const app = (request.headers.get('X-App') || '').toUpperCase();
    ctx.waitUntil(Promise.all([
      touch(db, s),
      db.prepare(`INSERT INTO activity (uid, day, app, n, w) VALUES (?, ?, ?, 1, ?)
                  ON CONFLICT (uid, day, app) DO UPDATE SET n = n + 1, w = w + excluded.w`)
        .bind(s.uid, kstDay(), APPS.includes(app) ? app : '기타', write ? 1 : 0).run().catch(() => {}),
    ]));

    if (m === 'GET') return out(JSON.stringify(await readNode(db, p.root, p.uid, p.segs)), 200, origin, origins);
    if (m === 'DELETE') { await writeNode(db, p.root, p.uid, p.segs, null); return out('null', 200, origin, origins); }
    let body;
    try { body = await request.json(); } catch { return fail(400, '잘못된 요청 형식'); }
    if (m === 'PUT') { await writeNode(db, p.root, p.uid, p.segs, body); return out(JSON.stringify(body ?? null), 200, origin, origins); }
    // PATCH — 적힌 아이들만 바꾼다
    if (body === null || typeof body !== 'object' || Array.isArray(body)) return fail(400, 'PATCH 는 객체만 받는다');
    for (const c of Object.keys(body)) {
      const more = c.split('/');
      if (!more.every(okSeg) || p.segs.length + more.length > MAX_DEPTH) return fail(400, '쓸 수 없는 열쇠');
      await writeNode(db, p.root, p.uid, [...p.segs, ...more], body[c]);
    }
    return out(JSON.stringify(body), 200, origin, origins);
  } catch (e) {
    if (e instanceof TooBig) return fail(413, '한 번에 담기에는 너무 큽니다');
    console.error('db failed', e?.message);
    return fail(500, '기록을 읽거나 쓰지 못했습니다');
  }
}

// ═══ 관리자 (의견함 창구가 열쇠를 확인한 뒤 부른다) ═════════
export async function adminView(db, q) {
  const view = q.get('view');
  if (view === 'users') {
    const since = kstDay(Date.now() - 6 * 86400e3);
    const [users, orphans] = await Promise.all([
      db.prepare(
        `SELECT a.id, a.name, a.status, a.admin, a.legacy, a.created, a.last_seen, a.memo,
                (SELECT coalesce(sum(n), 0) FROM activity x WHERE x.uid = a.id AND x.day >= ?) AS n7,
                (SELECT count(*) FROM udata u WHERE u.uid = a.id) AS rows
         FROM accounts a ORDER BY (a.status = 'pending') DESC, a.created DESC`).bind(since).all(),
      // 가입 전 아이디로 쌓인 기록 — 주인이 같은 아이디로 가입하면(승인 뒤) 이어진다
      db.prepare(
        `SELECT uid, count(*) AS rows, max(t) AS t FROM udata
         WHERE uid <> '' AND uid NOT IN (SELECT id FROM accounts) GROUP BY uid ORDER BY uid`).all(),
    ]);
    return { users: users.results || [], orphans: orphans.results || [] };
  }
  const id = q.get('id') || '';
  if (view === 'user') {
    const [account, activity, data, sessions] = await Promise.all([
      db.prepare(`SELECT id, name, status, admin, legacy, created, last_seen, memo FROM accounts WHERE id = ?`).bind(id).first(),
      db.prepare(`SELECT day, app, n, w FROM activity WHERE uid = ? AND day >= ? ORDER BY day DESC, app`)
        .bind(id, kstDay(Date.now() - 89 * 86400e3)).all(),
      db.prepare(`SELECT root, k, length(v) AS size, t FROM udata WHERE uid = ? ORDER BY root, k`).bind(id).all(),
      db.prepare(`SELECT created, seen, substr(ua, 1, 160) AS ua FROM sessions WHERE uid = ? ORDER BY seen DESC LIMIT 20`).bind(id).all(),
    ]);
    return { account: account || null, activity: activity.results || [], data: data.results || [], sessions: sessions.results || [] };
  }
  if (view === 'userdata') {
    const root = q.get('root') || '';
    if (![...ROOTS1, ...ROOTS2].includes(root) || !id) return { error: '알 수 없는 자리' };
    const segs = segsOf(q.get('k') || '');
    if (!segs.every(okSeg)) return { error: '알 수 없는 자리' };
    return { value: await readNode(db, root, id, segs) };
  }
  return null;
}

export async function adminUserPatch(db, u) {
  const id = typeof u?.id === 'string' ? u.id : '';
  if (!id) return '알 수 없는 이용자';
  if (u.del === 'data' || u.del === 'all') {
    const stmts = [
      db.prepare(`DELETE FROM udata WHERE uid = ?`).bind(id),
      db.prepare(`DELETE FROM activity WHERE uid = ?`).bind(id),
    ];
    if (u.del === 'all') stmts.push(db.prepare(`DELETE FROM sessions WHERE uid = ?`).bind(id), db.prepare(`DELETE FROM accounts WHERE id = ?`).bind(id));
    await db.batch(stmts);
    return null;
  }
  const a = await db.prepare(`SELECT id FROM accounts WHERE id = ?`).bind(id).first();
  if (!a) return '알 수 없는 이용자';
  if (u.del === 'account') {            // 계정만 지운다 — 기록은 남아 「가입 전 기록」이 된다
    await db.batch([db.prepare(`DELETE FROM sessions WHERE uid = ?`).bind(id), db.prepare(`DELETE FROM accounts WHERE id = ?`).bind(id)]);
    return null;
  }
  const stmts = [];
  if (u.status !== undefined) {
    if (!['active', 'pending', 'blocked'].includes(u.status)) return '알 수 없는 상태';
    stmts.push(db.prepare(`UPDATE accounts SET status = ? WHERE id = ?`).bind(u.status, id));
    if (u.status !== 'active') stmts.push(db.prepare(`DELETE FROM sessions WHERE uid = ?`).bind(id));
  }
  if (u.admin !== undefined) stmts.push(db.prepare(`UPDATE accounts SET admin = ? WHERE id = ?`).bind(u.admin ? 1 : 0, id));
  if (typeof u.memo === 'string') stmts.push(db.prepare(`UPDATE accounts SET memo = ? WHERE id = ?`).bind(u.memo.trim().slice(0, 500) || null, id));
  if (typeof u.name === 'string' && u.name.trim().length >= 2) stmts.push(db.prepare(`UPDATE accounts SET name = ? WHERE id = ?`).bind(u.name.trim().slice(0, 20), id));
  if (u.pw !== undefined) {             // 비밀번호를 잊은 사람 — 관리자가 임시 비밀번호를 정해 알려 준다
    if (!pwOk(u.pw)) return '비밀번호는 4자 이상이어야 합니다';
    const { salt, hash } = await hashPw(u.pw);
    stmts.push(db.prepare(`UPDATE accounts SET salt = ?, hash = ?, fails = 0, lock_until = 0 WHERE id = ?`).bind(salt, hash, id));
    stmts.push(db.prepare(`DELETE FROM sessions WHERE uid = ?`).bind(id));
  }
  if (u.logout) stmts.push(db.prepare(`DELETE FROM sessions WHERE uid = ?`).bind(id));
  if (!stmts.length) return '바꿀 것이 없습니다';
  await db.batch(stmts);
  return null;
}
