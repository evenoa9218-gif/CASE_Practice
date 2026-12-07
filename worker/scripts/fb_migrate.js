// 옛 Firebase(암호 없는 실시간 DB)의 기록을 D1(udata)로 옮긴다 — 로그인(아이디·비밀번호)을 넣으면서 한 번 쓴 도구.
//
//   node scripts/fb_migrate.js fetch  <폴더>          Firebase 다섯 뿌리를 <폴더>/*.json 으로 받는다(백업)
//   node scripts/fb_migrate.js sql    <폴더>          <폴더>/import.sql 과 rows.json(넣을 줄 목록)을 만든다
//   node scripts/fb_migrate.js check  <폴더> <rows>   wrangler d1 execute --json "SELECT root,uid,k,v FROM udata" 결과와 맞춰 본다
//   node scripts/fb_migrate.js wipe   <폴더>          받은 뿌리를 Firebase 에서 지운다(백업과 지금 값이 같을 때만)
//
// 넣기:  npx wrangler d1 execute grade-usage --remote --file <폴더>/import.sql
//
// 줄을 나누는 자리는 앱이 쓰는 자리와 같다(src/account.js 「기록 나무」):
//   users/<아이디>/info · stats/<모듈>/<열쇠> · stats/<모듈>/days/<날>   (criminal/users · public/users 도 같다)
//   edits/<모듈>/<문항> · feedbacks/<모듈>/<열쇠>                         (함께 쓰는 뿌리 — uid 는 빈 글)
// info 의 pin(옛 4자리 잠금)은 이제 안 쓰는 비밀값이라 옮기지 않는다. 백업 파일에는 남는다.
const fs = require('fs'), path = require('path');
const FB = 'https://project-1720248149706690221-default-rtdb.asia-southeast1.firebasedatabase.app';
const NODES = ['users', 'criminal', 'public', 'edits', 'feedbacks', 'notes_users', 'case_users'];
const [, , cmd, dir, extra] = process.argv;
if (!cmd || !dir) { console.log('쓰는 법은 파일 머리말에 있습니다.'); process.exit(1); }
const load = (n) => { const f = path.join(dir, n + '.json'); return fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : null; };
const okSeg = (s) => typeof s === 'string' && s !== '' && s.length <= 200 && s !== '__proto__' && !/[\u0000-\u001f/]/.test(s);
const isObj = (v) => v && typeof v === 'object' && !Array.isArray(v);

function rowsOf() {
  const rows = [], skip = [];
  const put = (root, uid, segs, v, t) => {
    if (v === null || v === undefined) return;
    if (![uid || 'x', ...segs].every(okSeg)) { skip.push([root, uid, segs.join('/')]); return; }
    rows.push({ root, uid, k: segs.join('/'), v: JSON.stringify(v), t });
  };
  const userRoot = (root, users) => {
    for (const [uid, node] of Object.entries(users || {})) {
      if (!isObj(node)) continue;
      const t = Number(node.info && node.info.lastSeen) || Number(node.lastSeen) || Date.now();
      for (const [key, val] of Object.entries(node)) {
        if (key === 'info' && isObj(val)) { const { pin, ...rest } = val; put(root, uid, ['info'], rest, t); continue; }
        if (key !== 'stats' || !isObj(val)) { put(root, uid, [key], val, t); continue; }
        for (const [mid, mod] of Object.entries(val)) {
          if (!isObj(mod)) { put(root, uid, ['stats', mid], mod, t); continue; }
          for (const [mk, mv] of Object.entries(mod)) {
            if (mk === 'days' && isObj(mv)) for (const [d, dv] of Object.entries(mv)) put(root, uid, ['stats', mid, 'days', d], dv, t);
            else put(root, uid, ['stats', mid, mk], mv, t);
          }
        }
      }
    }
  };
  userRoot('users', load('users'));
  userRoot('criminal/users', (load('criminal') || {}).users);
  userRoot('public/users', (load('public') || {}).users);
  const now = Date.now();
  for (const root of ['edits', 'feedbacks']) {
    for (const [mid, m] of Object.entries(load(root) || {})) {
      if (!isObj(m)) { put(root, '', [mid], m, now); continue; }
      for (const [q, v] of Object.entries(m)) put(root, '', [mid, q], v, now);
    }
  }
  return { rows, skip };
}

(async () => {
  if (cmd === 'fetch') {
    fs.mkdirSync(dir, { recursive: true });
    for (const n of NODES) {
      const r = await fetch(`${FB}/${n}.json`); const s = await r.text();
      if (!r.ok) throw new Error(n + ' ' + r.status);
      fs.writeFileSync(path.join(dir, n + '.json'), s);
      console.log(n, s.length);
    }
  } else if (cmd === 'sql') {
    const { rows, skip } = rowsOf();
    const q = (s) => "'" + String(s).replace(/'/g, "''") + "'";
    fs.writeFileSync(path.join(dir, 'import.sql'), rows.map((r) =>
      `INSERT OR REPLACE INTO udata(root,uid,k,v,t) VALUES(${q(r.root)},${q(r.uid)},${q(r.k)},${q(r.v)},${r.t});`).join('\n') + '\n');
    fs.writeFileSync(path.join(dir, 'rows.json'), JSON.stringify(rows));
    const by = {}; for (const r of rows) by[r.root] = (by[r.root] || 0) + 1;
    console.log('줄', rows.length, by, '사람', new Set(rows.filter((r) => r.uid).map((r) => r.uid)).size);
    // 어느 줄의 k 도 다른 줄 k 의 앞머리가 아니어야 한다
    const seen = new Set(rows.map((r) => r.root + '\n' + r.uid + '\n' + r.k));
    let clash = 0;
    for (const r of rows) { const s = r.k.split('/'); for (let i = 1; i < s.length; i++) if (seen.has(r.root + '\n' + r.uid + '\n' + s.slice(0, i).join('/'))) clash++; }
    console.log('앞머리 겹침', clash, '· 못 넣는 줄', skip.length, skip.slice(0, 5));
    if (clash || skip.length) process.exit(1);
  } else if (cmd === 'check') {
    const want = JSON.parse(fs.readFileSync(path.join(dir, 'rows.json'), 'utf8'));
    const got = JSON.parse(fs.readFileSync(extra, 'utf8').replace(/^﻿/, ''));
    const res = (Array.isArray(got) ? got[got.length - 1].results : got.results) || [];
    const m = new Map(res.map((r) => [r.root + '\n' + r.uid + '\n' + r.k, r.v]));
    let miss = 0, diff = 0;
    for (const r of want) { const v = m.get(r.root + '\n' + r.uid + '\n' + r.k); if (v === undefined) miss++; else if (v !== r.v) diff++; }
    console.log(`넣을 줄 ${want.length} · DB 줄 ${res.length} · 없음 ${miss} · 다름 ${diff}`);
    if (miss || diff) process.exit(1);
  } else if (cmd === 'wipe') {
    // 백업을 받은 뒤 누가 더 썼으면 지우지 않는다 — 다시 fetch → sql → 넣기부터
    for (const n of NODES) {
      const f = path.join(dir, n + '.json'); if (!fs.existsSync(f)) continue;
      const kept = fs.readFileSync(f, 'utf8');
      if (kept === 'null') continue;
      const live = await (await fetch(`${FB}/${n}.json`)).text();
      if (live !== kept) { console.log('✗', n, '백업 뒤에 바뀌었습니다 — 지우지 않음'); process.exitCode = 1; continue; }
      const r = await fetch(`${FB}/${n}.json`, { method: 'DELETE' });
      console.log(r.ok ? '지움' : '✗ ' + r.status, n);
    }
  } else console.log('모르는 명령:', cmd);
})().catch((e) => { console.error(e); process.exit(1); });
