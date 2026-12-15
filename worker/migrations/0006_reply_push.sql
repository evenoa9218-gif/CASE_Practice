-- 답장 알림 — 의견을 보낸 사람이 「답장 오면 알림 받기」를 켠 기기.
-- 관리자가 답장을 쓰면 그 의견의 cid(옛 의견은 로그인 ID)와 맞는 기기로 웹 푸시를 보낸다.
-- ⚠ 워커가 처음 쓸 때 같은 글로 스스로 만든다(src/index.js replySubsReady). 이 파일은 기록용이고, 돌려도 해가 없다.
CREATE TABLE IF NOT EXISTS fb_reply_subs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL DEFAULT (datetime('now')),
  endpoint TEXT NOT NULL UNIQUE, p256dh TEXT NOT NULL, auth TEXT NOT NULL,
  cid TEXT, uid TEXT, last_ok TEXT, last_err TEXT
);
