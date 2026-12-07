// 내 PC 에서 통합사이트 다섯 앱을 배포 경로 그대로 띄운다 — 로그인(/auth.js)·기록 잇기를 배포 전에 확인할 때.
//
//   1) worker 폴더에서  npx wrangler dev --port 8799 --local --var FEEDBACK_ADMIN_KEY:localtest
//   2) node scripts/devsite.js            → http://localhost:8920/
//
// /            허브(hub_site)        /MCQ/  선택형(MCQ_check)   /CASE_Practice/  사례형
// /RECORD_Practice/  기록형(RECORD)  /Core_Notes/  암기장
// /__api/*     → wrangler dev(8799). 워커는 배포 출처만 받으므로 Origin 을 배포 주소로 바꿔 넘긴다.
//               (auth.js·feedback-admin.html 은 localhost 에서 열리면 이 길을 쓴다)
const http = require('http'), fs = require('fs'), path = require('path');
const HOME = path.resolve(__dirname, '..', '..', '..');
const PORT = Number(process.argv[2]) || 8920, API = { host: '127.0.0.1', port: 8799 };
const ORIGIN = 'https://evenoa9218-gif.github.io';
const MOUNT = [
  ['/MCQ/', 'MCQ_check'], ['/CASE_Practice/', 'CASE_Practice'], ['/RECORD_Practice/', 'RECORD'], ['/Core_Notes/', 'Core_Notes'], ['/', 'hub_site'],
];
const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.png': 'image/png', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg', '.webmanifest': 'application/manifest+json', '.ico': 'image/x-icon' };

http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  if (u.pathname.startsWith('/__api/')) {
    const headers = { origin: ORIGIN };
    for (const h of ['content-type', 'authorization', 'x-app', 'content-length', 'user-agent']) if (req.headers[h]) headers[h] = req.headers[h];
    const p = http.request({ ...API, method: req.method, path: u.pathname.slice(6) + u.search, headers }, (r) => {
      const hd = { ...r.headers }; delete hd['access-control-allow-origin'];
      res.writeHead(r.statusCode, hd); r.pipe(res);
    });
    p.on('error', (e) => { res.writeHead(502); res.end('wrangler dev 가 떠 있지 않습니다: ' + e.message); });
    req.pipe(p);
    return;
  }
  let p = decodeURIComponent(u.pathname);
  for (const [pre, dir] of MOUNT) {
    if (!p.startsWith(pre) && p + '/' !== pre) continue;
    if (p + '/' === pre) { res.writeHead(301, { Location: pre }); return res.end(); }
    let f = path.join(HOME, dir, p.slice(pre.length));
    if (!f.startsWith(path.join(HOME, dir))) break;
    if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
    if (!fs.existsSync(f)) break;
    res.writeHead(200, { 'Content-Type': MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', 'Cache-Control': 'no-store' });
    return fs.createReadStream(f).pipe(res);
  }
  res.writeHead(404); res.end('not found');
}).listen(PORT, () => console.log(`통합사이트(로컬) http://localhost:${PORT}/`));
