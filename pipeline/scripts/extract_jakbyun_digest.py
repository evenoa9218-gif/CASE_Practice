"""「상법 작은 변사기」 정리본 PDF에서 변시 기출 사례(문제+모범답안)를 뽑는다.

왜
  민사법 변시 제3문(상법)은 15회차 전부 채점 근거가 없었다. 정연석 책과 박승수
  CBT실전답안은 민법·민사소송법(제1문·제2문)만 다루고, 「인사이트 상법」은 모의시험
  위주라 변시는 6회 한 건뿐이다. 그래서 제3문은 "공식 채점기준표·모범답안 없이
  평가"로 돌아가고 있었다.

원본
  PC `Desktop/2026/26. 10모대비/` 의 두 PDF. 장원석 『상법 작은 변사기』(2026. 2.)의
  183개 사례를 문제+모범답안으로 정리한 것이다(답안은 원서 해설을 간추린 정리본이고
  원서 쪽수가 사례마다 적혀 있다).
    9번  「상법 사례형 10모 예상순」   — 사례 하나가 한 쪽. 이걸 읽는다.
    11번 「상법 작은 변사기 쟁점별 묶음」 — 같은 글을 다른 폭으로 조판. 대조용.
  개인 자료라 저장소에는 없다. 결과(`pipeline/casebook/commercial_jakbyun_bar.json`)는
  저장소에 있으니 PDF 없이도 add_commercial_bar_answers.py 는 돌아간다.

읽는 법
  답안이 2단 조판이라 그냥 텍스트로 뽑으면 왼쪽·오른쪽 단이 줄마다 섞인다. 낱말
  좌표로 단을 가른 뒤(쪽 가운데 x=298), 전폭 줄(사실관계·설문) → 왼단 → 오른단
  순으로 읽는다.

  줄 끝에서 띄어 쓸지 붙일지는 PDF만으로는 알 수 없다(양쪽 정렬이라 줄 끝 빈칸이
  없다). **같은 글을 다른 폭으로 조판한 11번 PDF**에서 그 자리를 찾아 본다 — 거기서는
  줄 가운데에 오므로 빈칸이 있었는지가 보인다. 변시 51사례의 줄 이음 1,496곳 중
  1,457곳을 이렇게 확정했다. 나머지는 두 PDF 모두 줄 끝인 자리로 대부분 문단 경계다.

검증
  사례마다 적힌 「변시 N회」가 맞는지 우리 시험 지문과 대조한다. 설문 문장을 20자
  창으로 잘라 그 회차 지문에서 찾는데, 51사례 가운데 49건이 제3문 구간에서 발견됐다(정리본이
  사실관계를 줄여 쓴 2건은 설문·당사자·금액을 눈으로 확인). 하위 문항이 있는 회차
  (12·14·15회)는 설문 배점을 시험 문항 배점과 순서대로 맞춰 「제3문의N」을 정한다.

사용
  pip install pymupdf
  python pipeline/scripts/extract_jakbyun_digest.py <9번.pdf> <11번.pdf>
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "pipeline" / "casebook" / "commercial_jakbyun_bar.json"
MID = 298          # 2단의 경계 x
BULLETS = ("·", "▸", "•")


def page_lines(page):
    """한 쪽을 (종류, 글) 줄 목록으로. 종류: F 전폭 / L 왼단 / R 오른단."""
    lines = defaultdict(list)
    for x0, y0, x1, y1, w, b, l, _ in page.get_text("words"):
        lines[(b, l)].append((x0, y0, x1, y1, w))
    segs = []
    for ws in lines.values():
        ws.sort()
        cur = [ws[0]]
        for a, n in zip(ws, ws[1:]):
            # 같은 줄로 묶였어도 단 사이 골을 건너뛰면 가른다
            if n[0] - a[2] > 10 and a[2] <= MID + 8 and n[0] >= MID - 2:
                segs.append(cur)
                cur = [n]
            else:
                cur.append(n)
        segs.append(cur)
    out = []
    for s in segs:
        x0, x1 = min(w[0] for w in s), max(w[2] for w in s)
        kind = "L" if x1 <= MID + 6 else ("R" if x0 >= MID else "F")
        out.append((min(w[1] for w in s), x0, kind, " ".join(w[4] for w in s)))
    out.sort(key=lambda s: (round(s[0]), s[1]))
    res, left, right = [], [], []
    for _, _, kind, text in out:
        if kind == "F":
            res += left + right
            left, right = [], []
            res.append((kind, text))
        else:
            (left if kind == "L" else right).append((kind, text))
    return res + left + right


def pdf_pages(path):
    import pymupdf
    return [page_lines(p) for p in pymupdf.open(path)]


class Reference:
    """11번 PDF. 빈칸을 뺀 글자열과, 글자마다 그 앞이 붙음(0)/빈칸(1)/줄끝(2)이었는지."""

    def __init__(self, pages):
        chars, seps, sep = [], [], 2
        for lines in pages:
            for _, text in lines:
                if text.strip() in BULLETS:
                    continue
                for ch in text:
                    if ch == " ":
                        sep = max(sep, 1)
                        continue
                    chars.append(ch)
                    seps.append(sep)
                    sep = 0
                sep = 2
        self.text, self.seps = "".join(chars), seps
        self.stats = {"대조": 0, "문단": 0, "추정": 0}

    def joiner(self, a, t):
        da, dt = re.sub(r"\s", "", a)[-7:], re.sub(r"\s", "", t)[:7]
        i = self.text.find(da + dt)
        while i >= 0:
            s = self.seps[i + len(da)]
            if s != 2:
                self.stats["대조"] += 1
                return " " if s == 1 else ""
            i = self.text.find(da + dt, i + 1)
        # 11번에서도 줄 끝이다. 대개 문단 경계.
        if re.search(r"[.?)\]]$", a) or re.match(r"(→|\[|『|\d\)|\()", t):
            self.stats["문단"] += 1
            return "\n"
        self.stats["추정"] += 1
        return "" if re.match(r"(은|는|이|가|을|를|의|에|로|와|과|도|만)(\s|$)", t) else " "


HEAD = re.compile(r"^(\d+\.\s|\(\d+\)\s|[①-⑳]\s|\[설문|※|[Ⅰ-Ⅹ]+\.\s|〈|<)")


def render(lines, ref):
    out, bullet = [], False
    for _, t in lines:
        t = t.strip()
        if t in BULLETS:
            bullet = True
        elif bullet:
            out.append("· " + t)
            bullet = False
        elif HEAD.match(t) or not out:
            out.append(t)
        else:
            a = out[-1]
            title = (HEAD.match(a) and len(a) < 34 and not re.search(r"[.다)]$", a)
                     and not a.startswith(("[설문", "※", "·")))
            if title:
                out.append(t)
            else:
                out[-1] = a + ref.joiner(a, t) + t
    return "\n".join(out)


def parse_cases(pages, ref):
    cases = []
    for lines in pages:
        texts = [t for _, t in lines]
        m = re.match(r"사례 (\d+(?:-\d+)?) (.+)", texts[0]) if texts else None
        if not m:
            continue                      # 앞머리 목차 쪽
        cid, title = m.group(1), m.group(2)
        i, src = 1, None
        while not texts[i].startswith("10모 출제확률"):
            if re.fullmatch(r"\d{1,3}", texts[i]):
                pass
            elif src is None and re.search(r"변시 \d+회|모의|사시", texts[i]) and len(texts[i]) < 40:
                src = texts[i]
            else:
                title += " " + texts[i]
            i += 1
        book_page = None
        while book_page is None:
            pm = re.search(r"p\.(\d+)", texts[i])
            i += 1
            if pm:
                book_page = int(pm.group(1))
        rm = re.match(r"변시 (\d+)회", src or "")
        if rm:
            cases.append({"caseNo": cid, "title": title, "round": int(rm.group(1)),
                          "bookPage": book_page, "text": render(lines[i:], ref)})
    return cases


def norm(s):
    return re.sub(r"[^0-9A-Za-z가-힣一-鿿]", "", s)


def locate(q, problem):
    hits, n = [], 0
    for i in range(0, max(1, len(q) - 20), 7):
        n += 1
        p = problem.find(q[i:i + 20])
        if p >= 0:
            hits.append(p - i)
    hits.sort()
    return (hits[len(hits) // 2] if hits else -1), (len(hits) / n if n else 0)


def attach_exam(cases):
    """회차별로 시험 지문과 대조하고 문항(제3문·제3문의N)을 정한다."""
    by_round = defaultdict(list)
    for c in cases:
        by_round[c["round"]].append(c)
    for r, items in sorted(by_round.items()):
        eid = f"민사법_변시_{r}회_사례"
        exam = json.loads((ROOT / "data" / "민사법" / "exams" / f"{eid}.json").read_text("utf-8"))
        problem = norm(exam["problemText"])
        third = [g for g in exam["groups"] if g["key"].startswith("제3문")]
        start = min(len(problem), max(0, len(problem) * 55 // 100))
        for c in items:
            qs = re.findall(r"^\[설문[^\]]*\][^\n]*", c["text"], flags=re.M)
            c["points"] = [int(x) for q in qs for x in re.findall(r"\((\d+)점\)", q)]
            pos = [locate(norm(re.sub(r"^\[설문[^\]]*\]", "", q)), problem) for q in qs]
            found = [p for p, rate in pos if p >= 0]
            c["examId"], c["pos"] = eid, (min(found) if found else -1)
            c["matchRate"] = round(max((rate for _, rate in pos), default=0), 2)
            if found and min(found) < start:
                raise SystemExit(f"{eid} 사례 {c['caseNo']}: 제3문 구간 밖에서 발견됨")
        items.sort(key=lambda c: (c["pos"] if c["pos"] >= 0 else 0, c["bookPage"]))
        # 설문 배점을 시험 문항 배점에 순서대로 맞춘다(책에 없는 설문은 건너뜀)
        flat = [(g["key"], q["points"]) for g in third for q in g["questions"]]
        k = 0
        for c in items:
            keys = set()
            for pt in c["points"] or [None]:
                j = k
                while j < len(flat) and pt is not None and flat[j][1] != pt:
                    j += 1
                if j < len(flat):
                    keys.add(flat[j][0])
                    k = j + 1
            if len(third) == 1:
                keys = {third[0]["key"]}
            if len(keys) != 1:
                raise SystemExit(f"{eid} 사례 {c['caseNo']}: 문항을 못 정함 {keys}")
            c["groupKey"] = keys.pop()
        covered = sum(sum(c["points"]) for c in items)
        total = sum(g["points"] for g in third)
        for c in items:
            c["coveredPoints"], c["totalPoints"] = covered, total
        print(f"  {r:>2}회 {covered:>3}/{total}점  "
              + "  ".join(f"{c['groupKey']}←{c['caseNo']}{c['points']}"
                          + ("" if c["pos"] >= 0 else "(눈으로 확인)") for c in items))


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    ref = Reference(pdf_pages(sys.argv[2]))
    cases = parse_cases(pdf_pages(sys.argv[1]), ref)
    attach_exam(cases)
    cases.sort(key=lambda c: (c["round"], c["pos"] if c["pos"] >= 0 else 0, c["bookPage"]))
    for c in cases:
        c.pop("pos")
    OUT.write_text(json.dumps(cases, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"변시 사례 {len(cases)}건, 줄 이음 {ref.stats} → {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
