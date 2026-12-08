"""민사법 변시 제3문(상법)에 「상법 작은 변사기」 정리본 답안을 채점 근거로 붙인다.

왜
  변시 민사법 15회차 모두 제3문(상법)에는 모범답안이 없어, AI 채점이 "공식
  채점기준표·모범답안 없이 평가"로 돌아가고 화면에도 「사례집에 이 문항의
  모범답안이 없습니다」가 떴다. extract_jakbyun_digest.py 가 뽑아 둔 변시 사례
  51건(2~15회)을 회차·문항에 맞춰 `casebookAnswers` 에 넣는다.

알아둘 것
  - **1회는 이 책에 없다.** 그대로 근거 없음으로 남는다.
  - 회차에 따라 제3문 100점 중 일부 설문만 실려 있다(2회 45점, 7회 50점 등).
    그런 회차는 답안 머리에 "100점 중 N점분만 실려 있다"고 적는다 — 채점기가
    실리지 않은 설문까지 이 답안으로 재지 않도록.
  - 답안은 원서 해설을 간추린 정리본이다. 책 이름에 「정리본」이라고 밝힌다.
  - 머리글을 「제3문」「제3문의 2」로 달아 slice_basis.js 가 문항별로 가를 수 있게 한다.
    **붙인 뒤에는 slice_basis.js --write 를 다시 돌려야 한다**(답안 수가 바뀌어 sig 가 어긋난다.
    안 돌려도 틀린 조각이 가지는 않고 전체 전송으로 돌아갈 뿐이다).

사용
  python pipeline/scripts/add_commercial_bar_answers.py [--write]
  node pipeline/scripts/slice_basis.js --write
  여러 번 돌려도 같은 답안을 두 번 붙이지 않는다(이 책 답안을 걷어내고 다시 붙인다).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUBJECT = "민사법"
BOOK = "상법 작은 변사기(정리본)"
SRC = ROOT / "pipeline" / "casebook" / "commercial_jakbyun_bar.json"


def header(group_key):
    # 정연석 책의 머리글(「제1문의 2」)과 같은 꼴
    return group_key.replace("의", "의 ") if "의" in group_key else group_key


def main():
    write = "--write" in sys.argv
    by_exam = defaultdict(list)
    for c in json.loads(SRC.read_text("utf-8")):
        by_exam[c["examId"]].append(c)

    # 이 책에 없는 설문을 메운 다른 책(add_commercial_insight_bar_answers.py)이 있는 회차
    ins = ROOT / "pipeline" / "casebook" / "commercial_insight_bar.json"
    insight = {c["examId"] for c in json.loads(ins.read_text("utf-8"))} if ins.exists() else set()

    ipath = ROOT / "data" / SUBJECT / "index.json"
    index = json.loads(ipath.read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in index["exams"]}

    for eid, items in sorted(by_exam.items(), key=lambda kv: kv[1][0]["round"]):
        epath = ROOT / "data" / SUBJECT / "exams" / f"{eid}.json"
        exam = json.loads(epath.read_text(encoding="utf-8"))
        kept = [a for a in exam.get("casebookAnswers") or [] if a.get("book") != BOOK]
        covered, total = items[0]["coveredPoints"], items[0]["totalPoints"]
        added = []
        for n, c in enumerate(items):
            head = header(c["groupKey"])
            pts = "+".join(f"{p}점" for p in c["points"])
            lines = [head, "",
                     f"사례 {c['caseNo']} ({pts}) — {c['title']}",
                     f"〔장원석 「상법 작은 변사기」(2026. 2.) p.{c['bookPage']} 해설 정리본〕"]
            if n == 0 and covered < total:
                rest = ("나머지 설문은 「인사이트 상법 사례형 해설편」 답안에 있다."
                        if eid in insight else "나머지 설문은 모범답안이 없다.")
                lines.append(f"※ 이 회차 제3문 {total}점 중 이 책에 실린 설문은 {covered}점분이다. " + rest)
            added.append({
                "author": "장원석", "area": "상법", "book": BOOK,
                "caseNo": c["caseNo"], "header": head,
                "answerText": "\n".join(lines) + "\n\n" + c["text"],
            })
        exam["casebookAnswers"] = kept + added
        exam["casebookChars"] = sum(len(a.get("answerText") or "") for a in exam["casebookAnswers"])
        print(f"  {eid}: {len(added)}건 {sum(len(a['answerText']) for a in added):,}자"
              f" ({covered}/{total}점) → 채점 근거 {exam['casebookChars']:,}자")
        if write:
            epath.write_text(json.dumps(exam, ensure_ascii=False, indent=1), encoding="utf-8")
            it = by_id.get(eid)
            if it is not None:
                it["hasCasebook"] = True
                it["casebookChars"] = exam["casebookChars"]

    if write:
        ipath.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
        print("→ 기록함. 이어서 node pipeline/scripts/slice_basis.js --write")


if __name__ == "__main__":
    main()
