"""민사법 변시 제3문(상법)의 남은 빈 설문에 「인사이트 상법 사례형 해설편」 해설을 붙인다.

왜
  「상법 작은 변사기」 정리본(add_commercial_bar_answers.py)은 주제별 선별 수록이라
  1회 제3문 전부와 2·6·7·8·9·10·11·13·15회의 일부 설문(모두 16개, 350점)이 비어 있었다.
  PC 에 이미 있던 이정엽 「인사이트 상법 사례형 해설편」(2026)이 변시 1~15회를 회차별로
  다 싣고 있어, 빈 설문 몫 15개 사례만 뽑아 붙인다(pipeline/insight_bar/ 가 뽑은 결과가
  pipeline/casebook/commercial_insight_bar.json).

알아둘 것
  - 사실관계는 시험 지문과 같아 싣지 않았다. 설문과 해설만 있다.
  - 한 사례가 설문 둘을 함께 풀이한 것이 셋 있다(8회 17·18, 10회 17·18, 11회 15·16).
    그 가운데 하나는 작은 변사기 정리본에도 있어 두 책 답안이 함께 붙는다.
  - 붙인 뒤에는 slice_basis.js --write 를 다시 돌린다.

사용
  python pipeline/scripts/add_commercial_bar_answers.py --write        # 먼저(머리 안내문을 맞춘다)
  python pipeline/scripts/add_commercial_insight_bar_answers.py [--write]
  node pipeline/scripts/slice_basis.js --write
  여러 번 돌려도 같은 답안을 두 번 붙이지 않는다.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUBJECT = "민사법"
BOOK = "인사이트 상법 사례형 해설편"
SRC = ROOT / "pipeline" / "casebook" / "commercial_insight_bar.json"


def header(group_key):
    return group_key.replace("의", "의 ") if "의" in group_key else group_key


def main():
    write = "--write" in sys.argv
    by_exam = defaultdict(list)
    for c in json.loads(SRC.read_text("utf-8")):
        by_exam[c["examId"]].append(c)

    ipath = ROOT / "data" / SUBJECT / "index.json"
    index = json.loads(ipath.read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in index["exams"]}

    for eid, items in sorted(by_exam.items(), key=lambda kv: kv[1][0]["round"]):
        epath = ROOT / "data" / SUBJECT / "exams" / f"{eid}.json"
        exam = json.loads(epath.read_text(encoding="utf-8"))
        nos = {q["no"] for g in exam["groups"] for q in g["questions"]}
        kept = [a for a in exam.get("casebookAnswers") or [] if a.get("book") != BOOK]
        added = []
        for c in items:
            if not set(c["questionNos"]) <= nos:
                raise SystemExit(f"{eid}: 시험에 없는 문항 번호 {c['questionNos']}")
            pts = "+".join(f"{p}점" for p in c["points"])
            lines = [header(c["groupKey"]), "",
                     f"사례 {c['caseNo']} ({pts}) — {c['title']}",
                     f"〔이정엽 「인사이트 상법 사례형 해설편」(2026) p.{c['bookPage']} 해설. "
                     f"사실관계는 시험 지문과 같아 싣지 않았다〕"]
            added.append({
                "author": "이정엽", "area": "상법", "book": BOOK,
                "caseNo": c["caseNo"], "header": header(c["groupKey"]),
                "answerText": "\n".join(lines) + "\n\n" + c["text"],
            })
        exam["casebookAnswers"] = kept + added
        exam["casebookChars"] = sum(len(a.get("answerText") or "") for a in exam["casebookAnswers"])
        print(f"  {eid}: {len(added)}건 {sum(len(a['answerText']) for a in added):,}자"
              f" → 채점 근거 {exam['casebookChars']:,}자")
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
