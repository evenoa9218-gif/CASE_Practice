# -*- coding: utf-8 -*-
r"""박승수 「민법 기본사례」 286사례를 CASE_Practice 민사법 데이터에 얹는다.

    set CASE_PDF_ROOT=C:\작업\변호사시험\pdf
    python parse_parkss_toc.py
    python extract_parkss.py
    python build_parkss_민사법.py

로사정과 같은 **창작문제**로 넣는다(`build_rosajeong_민사법.py`와 같은 규약).
다른 점은 이 책이 **친족상속법 22사례를 다룬다**는 것이다 — 로사정에는 없는 영역이고,
노션 「로민정 단원」의 가족법 22단원을 채울 수 있는 유일한 자료다.

기존 데이터는 건드리지 않는다 — `민사법_박승수_*`만 걷어내고 새로 붙이므로 몇 번을 돌려도 같다.
"""
import json
import re
from collections import Counter

from parkss_titles import FIXED_TITLE
from paths import APP, CASEBOOK, REGISTRY
import parkss_text_fixes as F

DATA = APP / "data" / "민사법"
EXAMS = DATA / "exams"
BOOK = "민법 기본사례"
AUTHOR = "박승수"
BOOK_KEY = "박승수 민법 기본사례"
PREFIX = "민사법_박승수_"
UID = "me"                       # ma/mb/mc/md는 이미 쓰고 있다

MIN_LABEL = 4                    # 짧은 이름은 아무 데나 걸려 쟁점 매칭을 망친다
MAX_ISSUES = 12

PTS = re.compile(r"[(（]\s*(\d{1,3})\s*점\s*[)）]")
STARS = re.compile(r"\s*[(（]?\s*[★☆大*수]{1,4}\s*[)）]?\s*")
# 제목 끝에 붙은 기출 표시. 사례 메타로 따로 뽑는다.
SRC = re.compile(r"(변호사\s*['’`]?\s*\d\d|사시\s*기출|법전협\s*['’`]?\s*\d\d|"
                 r"법무사\s*['’`]?\s*\d\d|최근\s*변?경?\s*판[례레]\s*사?안?)")


# 제목에 남으면 안 되는 이물질. 개수를 세어 덜 깨진 쪽을 고른다.
TITLE_JUNK = re.compile(r"[^가-힣0-9\s()·\-—,.:'\"「」『』〈〉A-Za-z]")
# 본문 헤더는 `사레 274 …` 꼴이라 앞머리와 뒤의 기출표시를 떼야 비교가 된다.
HEAD_STRIP = re.compile(r"^\s*[사새시샤셔人ᄉ][^\d\s]{0,3}\s*\d{1,3}\s*")


def clean_title(t):
    t = STARS.sub(" ", t)
    t = SRC.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip(" .·-—()（）")
    return t


def best_title(toc_title, raw_header):
    """목차와 본문 헤더 중 **덜 깨진 쪽**을 제목으로 쓴다.

    둘 다 OCR이라 어느 쪽이 성한지는 사례마다 다르다(`낙태행위^ 샹속결격` 대
    `낙태행우！뫄 삼속결껵`). 이물질 개수로 고르고, 비기면 목차를 쓴다 —
    목차는 사례 번호와 짝이 맞는 것이 확인된 자료다.
    """
    a = clean_title(toc_title)
    b = clean_title(HEAD_STRIP.sub("", raw_header)) if HEAD_STRIP.match(raw_header) else ""
    if b and len(b) >= max(4, len(a) * 0.7) and _hangul(b) > _hangul(a) \
            and len(TITLE_JUNK.findall(b)) < len(TITLE_JUNK.findall(a)):
        return b
    return a or b or "(제목 확인 필요)"


def _hangul(s):
    """한글 비율. 낱말이 통째로 라틴으로 흘러버린 제목(`다바mi`)을 거른다."""
    return len(re.findall(r"[가-힣]", s)) / max(1, len(re.sub(r"\s", "", s)))


def load_cases():
    return json.load(open(CASEBOOK / "parkss_basic_cases.json", encoding="utf-8"))


def issue_matcher():
    reg = json.load(open(REGISTRY / "issues_민사법.json", encoding="utf-8"))
    pats = []
    for it in reg["issues"]:
        for name in [it["label"]] + it.get("aliases", []):
            key = re.sub(r"[\s·]", "", name)
            if len(key) >= MIN_LABEL:
                pats.append((key, it["id"]))
    pats.sort(key=lambda x: -len(x[0]))
    return pats, {it["label"]: it["id"] for it in reg["issues"]}


def questions_of(c):
    """설문을 나누고 «묻는 말»을 `ask` 에 채운다.

    **없는 배점을 지어내지 않는다.** 이 책은 286개 중 115개 사례에 배점을 아예
    매기지 않았다(`…서술하시오.1)`로 끝난다). 지면으로 확인한 사실이다.
    그런 사례는 `points=None`으로 두면 앱도 채점기도 배점을 표시하지 않는다.
    지문에 없더라도 답안·개요 소제목에 배점이 흩어져 있으면 그 합이 사례의 배점이다.

    **`ask` 를 비워 두면 화면에 「문1」 밑에 번호 `1` 만 덩그러니 뜬다**(2026-08-13).
    지문의 `(1)(2)(3)` 을 설문으로 갈라 채우고, 번호가 없는 사례는 마지막 물음
    문장 하나를 넣는다. 물음을 못 찾으면 빈 값으로 둔다 — 지어내지 않는다.
    """
    fact, split = F.split_questions(c["problemText"])
    asks = {n: body for n, body in split}

    def ask_for(n, total):
        if asks:
            return asks.get(n, "")
        return F.tail_question(c["problemText"]) if total == 1 else ""

    found = PTS.findall(c["problemText"])
    if len(found) >= 2:
        # 설문 번호가 없고 배점만 여럿이면 배점 표시를 경계로 잘라 각 물음을 뽑는다
        segs = []
        if not asks:
            prev = 0
            for m in PTS.finditer(c["problemText"]):
                segs.append(c["problemText"][prev:m.end()])
                prev = m.end()
        return [{"no": i, "points": int(v),
                 "ask": ask_for(i, len(found)) or
                        (F.tail_question(segs[i - 1]) if i - 1 < len(segs) else "")}
                for i, v in enumerate(found, 1)], False
    if len(found) == 1:
        return [{"no": 1, "points": int(found[0]), "ask": ask_for(1, 1)}], False

    # 배점이 없어도 설문 번호가 있으면 그대로 나눈다 — 화면의 「문1·문2」가 살아난다
    if len(asks) >= 2:
        return [{"no": n, "points": None, "ask": asks[n]}
                for n in sorted(asks)], True

    spread = PTS.findall(c["answerText"]) or PTS.findall(c["outlineText"])
    if spread:
        return [{"no": 1, "points": sum(int(v) for v in spread),
                 "ask": ask_for(1, 1)}], False
    return [{"no": 1, "points": None, "ask": ask_for(1, 1)}], True


def fact_summary(problem):
    t = re.sub(r"^[〈<][^〉>\n]*[〉>]\s*", "", problem.strip())
    t = re.sub(r"\s+", " ", t).strip()
    return t[:220]


def answer_text(c):
    """모범답안 + 답안 개요 + 여백 메모. 셋 다 값어치가 있어 표지만 달아 붙인다.

    **개요는 표다.** 책이 `요건 | 항변 | 소결` 3단으로 짜 놓은 사례풀이구조인데,
    스캔본이라 표 선이 벡터로 없어(`get_drawings()`가 비어 있다) 단 경계를
    글자 사이 빈 틈으로 짐작할 수밖에 없다. 113건은 단별로 되돌렸지만 나머지는
    단이 섞인 채로 남는다 — 잘못 자르면 지금보다 나빠서 손대지 않았다.
    본답안과 낱말이 절반만 겹쳐(중앙값 49%) 버릴 수도 없다. 그래서 **섞일 수
    있다고 적어 둔다** — 읽는 사람이 알고 보면 표라는 걸 알아볼 수 있다.

    여백 메모는 저자가 오른쪽 여백에 단 암기 포인트다("판례의 입장 숙지할 것!!").
    본답안과 31%만 겹치는 고유한 내용이라 그대로 싣는다.
    """
    t = c["answerText"]
    if c["outlineText"]:
        t += ("\n\n─── 답안 개요 (사례풀이구조 표 — 단이 섞여 보일 수 있음) ───\n"
              + c["outlineText"])
    if c["notes"]:
        t += "\n\n─── 여백 메모 (저자의 암기 포인트) ───\n" + "\n".join(c["notes"])
    return t


def build():
    cases = load_cases()
    pats, by_label = issue_matcher()

    exams_idx, new_cases, toc_parts = [], {}, {}
    for i, no in enumerate(sorted(cases, key=int), 1):
        c = cases[no]
        title = FIXED_TITLE.get(int(no)) or best_title(c["title"], c["rawHeader"])
        part = c["part"] or "제1편 민법총칙"
        eid = f"{PREFIX}{int(no):03d}_사례"
        flat = re.sub(r"[\s·]", "", c["problemText"] + c["answerText"])

        iids = []
        for key, iid in pats:
            if iid not in iids and key in flat:
                iids.append(iid)
            if len(iids) >= MAX_ISSUES:
                break

        qs, guessed = questions_of(c)
        groups = [{"key": f"문{q['no']}", "label": f"문{q['no']}",
                   "questions": [q], "points": q["points"] or 0} for q in qs]
        total = sum(q["points"] or 0 for q in qs)
        src = SRC.search(c["title"] + " " + c["rawHeader"])
        label = f"박승수 {int(no)} · {title}"

        (EXAMS / f"{eid}.json").write_text(json.dumps({
            "id": eid, "label": label,
            "problemText": c["problemText"],
            "rubricText": None,
            "casebookAnswers": [{
                "author": AUTHOR, "area": "민법", "book": BOOK,
                "caseNo": int(no), "header": f"모범답안 {int(no)}",
                "answerText": answer_text(c),
            }],
            "caseCitations": [], "statutes": [],
            "questions": qs, "groups": groups, "issueIds": iids,
        }, ensure_ascii=False), encoding="utf-8")

        exams_idx.append({
            "id": eid, "label": label, "examType": "창작문제",
            "year": 2025, "round": None, "hoi": None,
            "majorField": "민법", "subFields": [part, title],
            "issueIds": iids,
            "factSummary": fact_summary(c["problemText"]),
            "questions": qs,
            "groups": [{"key": g["key"], "label": g["label"],
                        "count": 1, "points": g["points"]} for g in groups],
            "totalPoints": total, "hasRubric": False, "hasCasebook": True,
            "unmappedKeywords": [],
            "source": BOOK_KEY, "part": part, "topic": title,
            "stars": c["stars"], "bookPage": c["bookPage"],
            "tag": src.group(0) if src else None,
            "pointsGuessed": guessed,
        })

        uid = f"{UID}{i:03d}"
        new_cases[uid] = {
            "title": label,
            "source": {"kind": "창작", "examId": eid,
                       "label": src.group(0) if src else "기본사례"},
            "area": "민법", "book": BOOK, "author": AUTHOR,
            "text": c["problemText"] + "\n\n" + answer_text(c),
        }
        toc_parts.setdefault(part, []).append({
            "uid": uid, "caseNo": int(no),
            "source": src.group(0) if src else "기본사례",
            "label": f"{title} — " + fact_summary(c["problemText"])[:60],
            "examId": eid, "groupKey": None, "kind": "창작",
        })

    _merge_index(exams_idx)
    _merge_casebook(new_cases, toc_parts)
    return exams_idx


def _merge_index(exams_idx):
    idx = json.load(open(DATA / "index.json", encoding="utf-8"))
    idx["exams"] = [e for e in idx["exams"] if not e["id"].startswith(PREFIX)] + exams_idx

    by_issue = {}
    for e in idx["exams"]:
        for i in e["issueIds"]:
            by_issue.setdefault(i, []).append(e["id"])
    idx["byIssue"] = by_issue

    reg = json.load(open(REGISTRY / "issues_민사법.json", encoding="utf-8"))
    known = {it["id"]: it for it in reg["issues"]}
    idx["issues"] = sorted(
        ({"id": i, "label": known[i]["label"], "path": known[i]["path"],
          "examCount": len(v)} for i, v in by_issue.items() if i in known),
        key=lambda x: -x["examCount"])
    idx["meta"]["examCount"] = len(idx["exams"])
    idx["meta"]["issueCount"] = len(idx["issues"])
    (DATA / "index.json").write_text(
        json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")


def _merge_casebook(new_cases, toc_parts):
    cb = json.load(open(DATA / "casebook_cases.json", encoding="utf-8"))
    cb = {k: v for k, v in cb.items() if not k.startswith(UID)}
    cb.update(new_cases)
    (DATA / "casebook_cases.json").write_text(
        json.dumps(cb, ensure_ascii=False), encoding="utf-8")

    toc = json.load(open(DATA / "casebook_toc.json", encoding="utf-8"))
    toc[BOOK_KEY] = {
        "meta": {"title": f"{AUTHOR} {BOOK} (2025)", "year": 2025},
        "parts": [{"title": f"{p} ({len(v)}사례)", "cases": v}
                  for p, v in toc_parts.items()],
    }
    (DATA / "casebook_toc.json").write_text(
        json.dumps(toc, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    ex = build()
    idx = json.load(open(DATA / "index.json", encoding="utf-8"))
    print(f"박승수 기본사례 {len(ex)}건 반영 → 민사법 시험 총 {idx['meta']['examCount']}건")
    print("  편별: " + " · ".join(f"{k} {v}" for k, v in Counter(e["part"] for e in ex).items()))
    print(f"  설문 {sum(len(e['questions']) for e in ex)}개 "
          f"(책에 배점이 없는 사례 {sum(1 for e in ex if e['pointsGuessed'])}건 — 표시 안 함)")
    print(f"  쟁점 매칭 {sum(len(e['issueIds']) for e in ex)}건 "
          f"(사례당 평균 {sum(len(e['issueIds']) for e in ex)/len(ex):.1f})")
    noiss = [e["id"] for e in ex if not e["issueIds"]]
    if noiss:
        print(f"  [주의] 쟁점 0건: {len(noiss)}건 {noiss[:5]}")
