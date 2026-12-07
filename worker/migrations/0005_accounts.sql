-- 계정(아이디·비밀번호)과 이용자 기록 — 2026-12-07
--
-- 전에는 아이디만 치면 들어왔고, 기록은 암호 없는 Firebase 에 있어서 아이디만 알면 남의 것이 읽혔다.
-- 이제 가입(아이디·비밀번호·실명) → 로그인 → 받은 표(세션)로만 자기 기록을 읽고 쓴다.
-- 비밀번호는 PBKDF2 로 갈아서 넣는다(원문은 어디에도 없다). 실명은 관리자 창구에서만 읽힌다.

CREATE TABLE IF NOT EXISTS accounts (
  id TEXT PRIMARY KEY,                    -- 로그인 아이디(대소문자 그대로). 기록 자리의 이름이기도 하다
  name TEXT NOT NULL,                     -- 실명 — 관리자만 본다
  salt TEXT NOT NULL,
  hash TEXT NOT NULL,                     -- PBKDF2-SHA256 10만 번
  status TEXT NOT NULL DEFAULT 'active',  -- active(이용) / pending(승인 대기) / blocked(중지)
  admin INTEGER NOT NULL DEFAULT 0,       -- 1이면 남의 기록도 읽는다(선택형 앱의 관리자 탭)
  legacy INTEGER NOT NULL DEFAULT 0,      -- 1이면 가입 전부터 그 아이디로 쌓인 기록이 있었다 → 승인해야 이어받는다
  created TEXT NOT NULL DEFAULT (datetime('now')),
  last_seen TEXT,
  fails INTEGER NOT NULL DEFAULT 0,       -- 연달아 틀린 횟수
  lock_until INTEGER NOT NULL DEFAULT 0,  -- 이 시각(ms)까지 로그인 잠금
  memo TEXT                               -- 관리자 메모
);

-- 로그인 표. 표 원문은 브라우저에만 있고 여기에는 SHA-256 만 둔다.
CREATE TABLE IF NOT EXISTS sessions (
  th TEXT PRIMARY KEY,
  uid TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT (datetime('now')),
  seen TEXT,
  ua TEXT
);
CREATE INDEX IF NOT EXISTS sessions_uid ON sessions(uid);

-- 이용자 기록. Firebase 에 있던 나무(JSON)를 길(k)마다 한 줄로 둔다.
--   root: users · criminal/users · public/users(선택형) · notes_users(암기장) · case_users(사례형·기록형) · edits · feedbacks
--   uid : 계정 아이디(함께 쓰는 edits·feedbacks 는 빈 글)
--   k   : 그 아래 길(stats/민법총칙/prog_1 …). 어느 줄의 k 도 다른 줄 k 의 앞머리가 아니다
CREATE TABLE IF NOT EXISTS udata (
  root TEXT NOT NULL,
  uid TEXT NOT NULL,
  k TEXT NOT NULL,
  v TEXT NOT NULL,
  t INTEGER NOT NULL,                     -- 고친 시각(ms)
  PRIMARY KEY (root, uid, k)
);
CREATE INDEX IF NOT EXISTS udata_uid ON udata(uid);

-- 이용 기록 — 사람·날(한국 날짜)·앱마다 요청 수(n)와 그중 쓰기 수(w)
CREATE TABLE IF NOT EXISTS activity (
  uid TEXT NOT NULL,
  day TEXT NOT NULL,
  app TEXT NOT NULL,
  n INTEGER NOT NULL DEFAULT 0,
  w INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (uid, day, app)
);
