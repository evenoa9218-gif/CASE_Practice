-- 홈 화면 위젯 — 2026-12-18
--
-- 위젯(폰 홈 화면)은 로그인을 못 한다. 그래서 공부 기록 요약만 따로 만들어, 본인이 「공개」를 켠 사람만
-- GET /widget/<아이디>.json 으로 누구나 읽게 한다. 끄면(기본) 404 다. 이름·답안·점수는 싣지 않는다.

-- 이용시간 — 사람·날(한국 날짜)·앱마다 「화면을 보며 손을 쓴」 초. 앱이 1분마다 조금씩 더해 보낸다(studylog.js).
CREATE TABLE IF NOT EXISTS studytime (
  uid TEXT NOT NULL,
  day TEXT NOT NULL,                      -- 2026-12-18 (한국 날짜)
  app TEXT NOT NULL,                      -- NOTES · MCQ · CASE · RECORD
  sec INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (uid, day, app)
);

-- 위젯 설정 — 공개 여부와 요약에 쓸 값
CREATE TABLE IF NOT EXISTS widget (
  uid TEXT PRIMARY KEY,
  pub INTEGER NOT NULL DEFAULT 0,         -- 1이면 /widget/<아이디>.json 을 누구나 읽는다
  goal INTEGER,                           -- 선택형 하루 목표(허브 「오늘」 칸과 같은 값)
  dday TEXT,                              -- 시험일
  notes TEXT,                             -- 암기장이 보낸 회독 요약(JSON) — 암기장 진도는 그 기기에서만 계산된다
  t INTEGER                               -- 고친 시각(ms)
);
