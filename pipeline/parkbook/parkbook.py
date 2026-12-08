# 박승수 「민법 기본사례」(2025판, 848쪽 · 286사례) → 사이트 답안(민사법_박승수_NNN_사례 의 사례집 모범답안)
#
#   python parkbook.py 50            사례 하나를 화면에
#   python parkbook.py all           전부 세우고 보고 + park.txt
#   python parkbook.py all --check   세운 답안이 사이트 데이터와 같은지만 본다(다르면 사례 번호를 적고 종료 코드 1)
#   python parkbook.py all --write   data\민사법\exams\민사법_박승수_*_사례.json 의 답안을 갈아 끼운다
#   python parkbook.py all --reread  쪽을 처음부터 다시 읽어 본다(스캔이 있는 PC 에서만). 사이트 데이터는 건드리지 않는다
#
# ⚠ 답안은 **엮어 둔 글(keep\park_pre.json) + 손 교정 표**로 세운다(2026-12-08 부터 기본. 옛 --post).
#   쪽을 다시 읽으면 낱말 고르기가 그때의 사이트 데이터(낱말집·아는 판례번호)에 기대므로 읽을 때마다 글이 조금씩 달라지고,
#   손 교정 표는 「지금 글 → 바른 글」 짝이라 자리를 잃는다. 2026-12-07 에 그렇게 49사례가 옛 오독으로 돌아갔다.
#   286사례 모두 쪽 그림과 대조가 끝났으니 다시 읽을 까닭이 없다. 고칠 것은 손 교정 표에 적는다.
#   그날 자리를 잃은 교정은 park_sealfix.py(park_seal.py 가 만든다)가 확정 본문 기준으로 다시 잡아 둔다.
#
# 사례의 쪽 범위는 옛 파이프라인이 목차로 맞춰 둔 것(CASE_Practice\pipeline\casebook\parkss_basic_cases.json)을 쓴다.
# 문제(사실관계·설문)는 이미 지면과 대조해 고쳐 둔 problemText 가 있으니 손대지 않고, **답안만** 다시 세운다.
#
# 한 쪽은 네 갈래다(park_pages.py 가 쪽 그림에서 찾아 둔다):
#   사실관계 상자(첫 쪽) — 버린다(문제)        사례풀이 구조 표 — 「▣ 사례풀이 구조」 곁상자로, 칸 차례대로
#   메모 상자 — 「▣ 메모」 곁상자로, 그 옆 문단 뒤에   본문 — 제목(Ⅰ. / 1. / 가.)과 문단
#
# 읽는 이: 윈도 OCR 300dpi(낱말 상자 — 자리를 가르는 데 쓴다) · 250·360(줄) · PDF 글자층(글자마다 상자).
#   이 책은 스캔이 흐려 윈도 OCR 이 닮은 글자를 많이 틀린다(이행지체→이행자체, 사안→시안, 가능함→기능힘).
#   글자층은 글자를 훨씬 잘 읽지만 밑줄 친 데에 마침표를 끼우고 낱말을 붙이며, 당사자 한자를 틀린다(乙→江·心·己·Z).
#   → 띄어쓰기는 OCR, 글자는 낱말마다 고른다(charmerge.cmerge + choose).
import collections, functools, glob, io, json, os, re, statistics, sys
HERE = os.path.dirname(os.path.abspath(__file__))
_IN_REPO = os.path.basename(os.path.dirname(HERE)) == 'pipeline'      # 저장소(CASE_Practice\pipeline\parkbook) 안에서 돌 때
# 자리는 환경변수로 바꿀 수 있다. 저장소 안에서는 저장소 것을, PC 작업 폴더(_civil\tools)에서는 옛 자리를 쓴다.
CASE = os.environ.get('PARK_CASE') or (os.path.dirname(os.path.dirname(HERE)) if _IN_REPO else r'C:\Users\82109\CASE_Practice')
OUT = os.environ.get('PARK_OUT') or (os.path.join(CASE, 'pipeline', 'work', 'parkbook') if _IN_REPO else r'C:\Users\82109\_civil\out')
KEEP = os.environ.get('PARK_KEEP') or (os.path.join(HERE, 'keep') if _IN_REPO else OUT)   # 엮어 둔 글(park_pre.json)·쪽 뼈대(park_sym_*.json)
PDF = os.environ.get('PARK_PDF') or r'C:\Users\82109\_scan\src\park25.pdf'
SCAN = os.environ.get('PARK_SCAN') or r'C:\Users\82109\_scan\out'
for _p in (r'C:\Users\82109\_kcase\tools', r'C:\Users\82109\_civil\tools', r'C:\Users\82109\_crim\tools') + tuple(
        x for x in (os.environ.get('PARK_TOOLS') or '').split(os.pathsep) if x):
    sys.path.insert(0, _p)
sys.path.insert(0, HERE)
# 쪽을 읽는 모듈(스캔·OCR 이 있는 PC 에서만 있다). --post 는 엮어 둔 글에서 시작하므로 없어도 된다.
try:
    import fitz
    import consensus as C
    import confuse
    import join_rule
    import casenum
    import charmerge
    import jobook as J
    READERS = None
except ImportError as _e:
    READERS = str(_e)
    fitz = C = confuse = join_rule = casenum = charmerge = None

    class J:                                   # --post 가 쓰는 것만
        LOG = collections.Counter()
        choose = None

os.makedirs(OUT, exist_ok=True)
DATA = os.path.join(CASE, 'data', '민사법', 'exams')
BOOK = '민법 기본사례'
LOG = collections.Counter()
WARN = []
TAGS = []
from park_tagtext import TAG_TEXT            # 제목 옆 작은 글씨 57곳을 쪽 그림대로(자리 열쇠 → 글)
from park_fix import FIX as HANDFIX
from park_fix import RANGEFIX
try:
    from park_sealfix import RETIRED, SEAL     # 엮어 둔 글이 바뀌어 자리를 잃은 교정 · 확정 본문에 맞추는 줄 교정(park_seal.py)
except ImportError:
    RETIRED, SEAL = {}, {}
MISS = []                                      # 자리를 못 찾은 교정 (표, 사례, 열쇠) — park_seal.py 가 본다


def miss(table, no, key, msg):
    MISS.append((table, no, key, msg))
    if key not in RETIRED.get(table, {}).get(no, ()):
        WARN.append(msg)

try:
    from park_bodyfix import PROB as PROBFIX       # 문제 글 손 교정(2026-11-26~)
except ImportError:
    PROBFIX = {}
try:
    from park_bodyfix import QADD                  # 빠진 설문 채우기 — {사례: [{no, points, ask}]}
except ImportError:
    QADD = {}
try:
    from park_bodyfix import ALL as ALLFIX         # 사례 안 되풀이 오독 일괄 교정 — {사례: [(지금, 바른)]}
except ImportError:
    ALLFIX = {}
try:
    from park_memofix import MEMOFIX           # 메모 상자 800줄을 쪽 그림과 대조해 고친 것(2026-11-19)
except ImportError:
    MEMOFIX = {}
try:
    from park_tabfix import TABFIX             # 사례풀이 구조 표를 쪽 그림과 대조해 고친 것(표 하나 = (지금 줄들, 바른 줄들))
except ImportError:
    TABFIX = {}
REAL_GI = {22, 81, 204, 220, 250, 281}       # 이 사례들에만 진짜 「己」가 나온다(지면 대조) — 나머지의 己 는 乙
S = 300 / 72


# ── 읽을 것 ───────────────────────────────────────────────────
def load(post=False):
    W, ALT = {}, []
    if not post:                                 # --post 는 스캔을 읽지 않는다
        for f in glob.glob(os.path.join(SCAN, 'park25_w300_*.json')):
            W.update(json.load(io.open(f, encoding='utf-8')))
        ALT = [json.load(io.open(os.path.join(SCAN, 'park25_s%d.json' % d), encoding='utf-8')) for d in (250, 360)]
    SYM = {}
    for f in glob.glob(os.path.join(KEEP, 'park_sym_*.json')):
        SYM.update(json.load(io.open(f, encoding='utf-8')))
    CASES = json.load(io.open(os.path.join(CASE, 'pipeline', 'casebook', 'parkss_basic_cases.json'), encoding='utf-8'))
    return W, ALT, SYM, CASES


_DOC = None


@functools.lru_cache(maxsize=64)
def layer_chars(p):
    """글자층의 글자마다 [x0, x1, y0, y1, 글자] (300dpi). 줄 안의 띄어쓰기도 글자로 들어 있다."""
    global _DOC
    if _DOC is None:
        _DOC = fitz.open(PDF)
    out = []
    for b in _DOC[p - 1].get_text('rawdict')['blocks']:
        for l in b.get('lines', []):
            for sp in l['spans']:
                for ch in sp['chars']:
                    x0, y0, x1, y1 = ch['bbox']
                    out.append((x0 * S, x1 * S, y0 * S, y1 * S, ch['c']))
    return out


def layer_text(p, x0, x1, y0, y1):
    """그 자리(줄 하나)의 글자층 글. 글자 가운데가 상자 안에 든 것만, 왼쪽에서 오른쪽으로."""
    cs = [c for c in layer_chars(p) if x0 - 6 <= (c[0] + c[1]) / 2 <= x1 + 6 and y0 - 4 <= (c[2] + c[3]) / 2 <= y1 + 4]
    cs.sort(key=lambda c: c[0])
    return J.norm_layer(''.join(c[4] for c in cs)).strip()


# ── 낱말 고르기 ───────────────────────────────────────────────
KANA = re.compile('[ぁ-ヿ]')
JOSA = '은는이가을를의에과와도로만'
CUR = {'no': 0}
_choose = J.choose


def choose(a, b):
    """a = 글자층 글자로 적은 낱말, b = OCR 낱말."""
    if a == b:
        return a
    # 당사자: 글자층은 乙을 江·心·石·己·Z 로, 丙을 內·因·西·雨 로, 戊를 成 으로 읽는다
    if re.match(r'^[乙丙丁戊甲]', b) and re.match(r'^[江心石己Z內因西雨成]', a) and a[1:] == b[1:]:
        if not (a[0] == '己' and CUR['no'] in REAL_GI):
            return b
    if KANA.search(a) and not KANA.search(b):
        return b
    # 동그라미: 글자층의 ①②③ 은 맞다. ㉠㉡㉢ 은 OCR 이 맞게 읽는다(글자층은 0·©·Q)
    if re.match(r'^[①-⑮]', a):
        return a
    if re.match(r'^[㉠-㉣]', b) and re.match(r'^[0OQ©®@Ⓒⓒ]', a):
        return b[0] + a[1:] if len(a) == len(b) else b
    ba, bb = J.bare(a), J.bare(b)
    if ba and bb and ba == bb:
        return b                                    # 문장부호만 다르다 — 부호는 OCR
    r = _choose(a, b)
    # 글자는 글자층 것을 쓰더라도 끝의 마침표·쉼표는 OCR 쪽
    if r == a and len(a) > 1 and len(b) > 1 and a[-1] in '.,' and b[-1] in '.,' and a[-1] != b[-1]:
        r = a[:-1] + b[-1]
    return r


def tidy(t, no):
    t = t.translate(J.FULLW)
    t = re.sub(r'(?<![A-Za-z])Z(?=[' + JOSA + r'](?:[\s,.)]|$)|[' + JOSA + r'][가-힣]{0,2}(?:[\s,.)]|$))', '乙', t)   # 「Z은」= 乙은 (「Z토지」는 그대로)
    if no not in REAL_GI:
        t = re.sub(r'(?<![一-鿿])己(?![一-鿿])', '乙', t)
    t = re.sub(r'(?<![一-鿿])[江心石](?=[' + JOSA + r'])', '乙', t)
    t = re.sub(r'(?<![一-鿿])[內因西雨](?=[' + JOSA + r'])', '丙', t)
    t = re.sub(r'(?<![一-鿿])成(?=[' + JOSA + r'])', '戊', t)
    t = re.sub(r'제\s+(\d+)\s*(조|항|호)', r'제\1\2', t)
    t = re.sub(r'(?<=[가-힣])[/|](?=[가-힣])', '', t)
    t = re.sub(r'(?<=[가-힣])\s?[•・ㆍ]\s?(?=[가-힣])', '·', t)
    t = re.sub(r'\s+([,.])(?=\s|$)', r'\1', t)
    t = re.sub(r'\(\s+', '(', t)
    t = re.sub(r'\s+\)', ')', t)
    return re.sub(r'[ \t]{2,}', ' ', t).strip()


def piece_text(p, x0, x1, y0, y1, ocr, ALT):
    """줄 토막 하나의 글: OCR 300 → 다른 해상도와 다수결 → 글자층과 글자 단위로 맞대어 고름."""
    ps = str(p)
    row = [x0, x1, ocr, y0, y1]
    alts = []
    for A in ALT:
        m = [o for o in A.get(ps, []) if C.same_row(row, o) and o[0] >= x0 - 40 and o[1] <= x1 + 40]
        alts.append(' '.join(o[2] for o in sorted(m, key=lambda o: o[0])))
    txt, ch = C.consensus_line(ocr, alts)
    LOG['OCR 다수결로 바꾼 토막'] += len(ch)
    lay = layer_text(p, x0, x1, y0, y1)
    if lay:
        m = charmerge.cmerge(lay, txt, choose)
        if m is not None:
            return m
        LOG['글자층과 안 맞는 줄'] += 1
    else:
        LOG['글자층이 없는 줄'] += 1
    return txt


# ── 판례 딱지 ─────────────────────────────────────────────────
# 이 책은 판례 사건번호를 문장·제목 끝에 **작고 좁은 글씨**로 붙여 둔다. 쪽 전체를 읽을 때는 거의 깨진다
# (「없다.200자42310」「전,2002다11젼」). 그 자리만 잘라 키워 읽으면 맞게 나온다 → 여러 번(해상도·가로 늘림) 읽어
# 사건번호 꼴로 가장 많이 나온 것, 아는 번호(사이트 자료)에 있는 것을 고른다.
_ENG = None
_PIX = {}


def page_ink(p):
    """쪽 그림(300dpi)의 먹 자리(참/거짓). 마지막 쪽만 들고 있는다."""
    import numpy as np
    if p not in _PIX:
        _PIX.clear()
        global _DOC
        if _DOC is None:
            _DOC = fitz.open(PDF)
        pix = _DOC[p - 1].get_pixmap(dpi=300)
        a = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3].astype('int16')
        _PIX[p] = a.sum(axis=2) < 560
    return _PIX[p]


def small_tail(p, x0, x1, y0, y1):
    """줄 토막의 오른쪽 끝에 **키 작은 글자**가 이어진 구간이 있으면 그 시작 x. 없으면 None."""
    import numpy as np
    ink = page_ink(p)[max(0, y0 - 6):y1 + 6, x0:x1 + 4]
    if ink.size == 0:
        return None
    H = y1 - y0
    cols = ink.any(axis=0)
    top = np.where(cols, ink.argmax(axis=0), 10 ** 6)
    bot = np.where(cols, ink.shape[0] - ink[::-1].argmax(axis=0), -1)
    w, n = 20, ink.shape[1]
    start = None
    for e in range(n, w, -4):
        seg_t, seg_b = top[e - w:e], bot[e - w:e]
        if not (seg_b > 0).any():
            continue
        hgt = seg_b.max() - seg_t.min()
        if hgt <= 0.74 * H:
            start = e - w
        else:
            break
    if start is None or n - start < 70:
        return None
    return x0 + start


def read_box(p, x0, y0, x1, y1):
    """그 자리만 잘라 여러 번 읽는다 → 읽은 글들."""
    global _ENG, _DOC
    import asyncio
    from PIL import Image
    from reocr import ocr_png
    if _ENG is None:
        from winsdk.windows.media.ocr import OcrEngine
        from winsdk.windows.globalization import Language
        _ENG = OcrEngine.try_create_from_language(Language('ko'))
    if _DOC is None:
        _DOC = fitz.open(PDF)
    clip = fitz.Rect((x0 - 6) / S, (y0 - 8) / S, (x1 + 6) / S, (y1 + 8) / S)
    outs = []
    for dpi in (300, 450, 600):
        pix = _DOC[p - 1].get_pixmap(dpi=dpi, clip=clip)
        img = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
        for sx in (1.0, 1.4):
            im = img if sx == 1.0 else img.resize((int(img.width * sx), img.height), Image.LANCZOS)
            pad = Image.new('RGB', (im.width + 300, im.height + 160), 'white')
            pad.paste(im, (150, 80))
            buf = io.BytesIO()
            pad.save(buf, 'PNG')
            rows = asyncio.run(ocr_png(_ENG, buf.getvalue()))
            outs.append(''.join(r[2] for r in rows).replace(' ', ''))
    return outs


CITE = re.compile(r'((?:19|20)?\d{2})(' + casenum.TYPES + r')(\d{1,7})') if casenum else None      # 쪽을 읽을 때만 쓴다
KNOWN = None
CITE_MISS = []
try:
    from park_citetext import CITE_TEXT        # 못 읽던 판례 딱지를 쪽 그림대로(자리 열쇠 → 글, '' = 딱지가 아님)
except ImportError:
    CITE_TEXT = {}


def read_cite(p, x0, y0, x1, y1, where=''):
    """판례 딱지 자리 → 「(2007다42310)」「(전합 2002다1178)」. 못 읽으면 None."""
    global KNOWN
    if KNOWN is None:
        KNOWN = casenum.known()
    ck = '%d:%d' % (p, int(y0) // 10 * 10 + int(x0) // 100)
    if ck in CITE_TEXT:                         # 쪽 그림을 보고 적어 둔 것(못 읽던 딱지)
        LOG['판례 딱지를 쪽 그림대로 적음'] += 1
        return CITE_TEXT[ck] or None
    reads = read_box(p, x0, y0, x1, y1)
    cands = collections.Counter()
    for t in reads:
        for m in CITE.finditer(t):
            cands[m.group(1) + m.group(2) + m.group(3)] += 1
    jeon = sum(1 for t in reads if re.match(r'^[\[(]?[전젠][)\]합]', t)) >= 2
    if not cands:
        # 연도가 깨진 것(「20T다1178」「2끄다1178」): 종류+번호가 같은 아는 번호가 하나뿐이면 그것
        tails = collections.Counter()
        for t in reads:
            for m in re.finditer(r'(' + casenum.TYPES + r')(\d{3,7})(?!\d)', t):
                tails[m.group(1) + m.group(2)] += 1
        for tail, n in tails.most_common(2):
            ks = [k for k in KNOWN if k.endswith(tail) and re.fullmatch(r'(?:19|20)?\d{2}' + re.escape(tail), k)]
            if len(ks) == 1:
                LOG['판례 딱지: 깨진 연도를 아는 번호로 메움'] += 1
                return '(%s%s)' % ('전합 ' if jeon else '', ks[0])
        LOG['판례 딱지를 못 읽음'] += 1
        WARN.append('%s (pdf %d): 판례 딱지를 못 읽음 — %s' % (where, p, reads[:3]))
        CITE_MISS.append({'where': where, 'p': p, 'box': [int(x0), int(y0), int(x1), int(y1)], 'reads': reads[:3]})
        return None
    best = max(cands, key=lambda k: (cands[k] + (3 if KNOWN[k] else 0), KNOWN[k]))
    LOG['판례 딱지를 다시 읽음'] += 1
    return '(%s%s)' % ('전합 ' if jeon else '', best)


TAIL = re.compile(r'^(.*?[가-힣.)\]])((?:[\[(]?[전젠][)\]]?)?[,.]?\d{2,4}\S{0,3}\d{2,}|\d[^가-힣\s]{3,})$')


# ── 쪽 가르기 ─────────────────────────────────────────────────
def tables_of(sym, rows):
    """가로선 묶음 → 표 [(y0, y1, x0, x1, [가로선 y…])]. 이웃한 두 가로선 사이에 **큰 글씨 줄이 없으면** 같은 표다."""
    hl = sorted(sym.get('hl') or [])
    if len(hl) < 2:
        return []
    big = [r for r in rows if r[4] - r[3] >= 36 and r[1] - r[0] > 120]
    out, cur = [], [hl[0]]
    for a, b in zip(hl, hl[1:]):
        between = [r for r in big if a[0] + 4 < (r[3] + r[4]) / 2 < b[0] - 4 and not in_any(r, sym.get('memo') or [])]
        if b[0] - a[0] <= 900 and not between:
            cur.append(b)
        else:
            if len(cur) >= 2:
                out.append(cur)
            cur = [b]
    if len(cur) >= 2:
        out.append(cur)
    return [(g[0][0] - 3, g[-1][0] + 3, min(l[1] for l in g), max(l[2] for l in g), [l[0] for l in g]) for g in out]


def in_any(r, boxes, pad=6):
    cx, cy = (r[0] + r[1]) / 2, (r[3] + r[4]) / 2
    return any(b[0] - pad <= cx <= b[2] + pad and b[1] - pad <= cy <= b[3] + pad for b in boxes)


def split_rows(rows, sym, tabs):
    """OCR 줄을 낱말 자리로 갈라 → 본문 토막·메모 토막(상자 번호)·표 토막(표 번호). 토막 = [x0, x1, 글, y0, y1]"""
    memo = sym.get('memo') or []
    body, memos, tab = [], collections.defaultdict(list), collections.defaultdict(list)
    for r in rows:
        y0, y1 = r[3], r[4]
        cy = (y0 + y1) / 2
        groups = []                                  # (종류, 번호, [낱말…])
        for w in r[5]:
            cx = (w[0] + w[1]) / 2
            k = next((i for i, b in enumerate(memo) if b[0] - 6 <= cx <= b[2] + 6 and b[1] - 8 <= cy <= b[3] + 8), None)
            if k is not None:
                key = ('m', k)
            else:
                t = next((i for i, tb in enumerate(tabs) if tb[0] <= cy <= tb[1] and tb[2] - 30 <= cx <= tb[3] + 30), None)
                key = ('t', t) if t is not None else ('b', 0)
            if groups and groups[-1][0] == key:
                groups[-1][1].append(w)
            else:
                groups.append((key, [w]))
        for key, ws in groups:
            piece = [ws[0][0], ws[-1][1], ' '.join(w[2] for w in ws), y0, y1, ws]
            if key[0] == 'm':
                memos[key[1]].append(piece)
            elif key[0] == 't':
                tab[key[1]].append(piece)
            else:
                body.append(piece)
    return body, memos, tab


MARK = re.compile(r'^(?:[①-⑮㉠-㉻]|\(\s?\d{1,2}\s?\)|\(\s?[가나다라마바사아자차카타파하]\s?\)|\d{1,2}\s?[.．]|[가나다라마바사아자차카타파하]\s?[.．]|[ⅠⅡⅢⅣⅤⅥIVX]{1,3}\s?[.．]|[-–—·•∙]|.{0,2}\.\'\.)')


def cell_lines(pieces, p, ALT, no):
    """표 칸 하나의 토막들 → 줄(글). 번호·기호로 시작하지 않는 줄은 앞줄에 잇는다."""
    out = []
    for pc in sorted(pieces, key=lambda q: (q[3], q[0])):
        t = tidy(piece_text(p, pc[0], pc[1], pc[3], pc[4], pc[2], ALT), no)
        if not t:
            continue
        if out and not MARK.match(t) and pc[3] - out[-1][1] < 70:
            out[-1][0] = join_rule_join(out[-1][0], t)
            out[-1][1] = pc[3]
        else:
            out.append([t, pc[3]])
    return [t for t, _ in out]


def join_rule_join(a, t):
    x, y = a.split(' ')[-1], t.split(' ')[0]
    sx, sy = x.strip(C.STRIP), y.strip(C.STRIP)
    if re.fullmatch('[甲乙丙丁戊己庚A-Z][가-힣]{1,2}', sx):
        return a + ' ' + t                           # 「乙은 / 낙태의」— 당사자+조사는 낱말집 점수를 못 믿는다
    if sx and sy and x == x.rstrip(C.STRIP) and y == y.lstrip(C.STRIP) and not re.search(r'\d$', sx) and not re.search(r'^\d', sy):
        kc, kx, ky = C.known(sx + sy), C.known(sx), C.known(sy)
        if kc >= 0.9 and min(kx, ky) < 0.9:
            return a + t
        if kc < 0.6 and min(kx, ky) >= 0.6:
            return a + ' ' + t
        if kc >= 0.9 and min(kx, ky) >= 0.9:
            return a + ('' if C.V[sx + sy] >= 2 and C.V[sx + sy] >= 0.05 * min(C.V[sx], C.V[sy]) else ' ') + t
    return a + (' ' if join_rule.need_space(a, t, 10 ** 6, 0) else '') + t


def table_lines(tb, pieces, sym, p, ALT, no):
    """표 하나 → 줄들. 가로선 사이 띠마다 세로선으로 칸을 내고,
    · 칸 가름이 같은 띠가 잇달리면 **칸별로**(왼쪽 칸을 끝까지, 다음 칸 …) — 「1. 요건 | 2. 항변 | 3. 소결」 꼴
    · 왼쪽 칸이 좁은 두 칸짜리(「1. 관습법의 의의 | (1) … (2) …」)는 왼쪽 줄 묶음마다 오른쪽 줄을 짝지어 **줄별로**"""
    y0, y1, x0, x1, ys = tb
    vl = sym.get('vl') or []
    bands = []
    for ya, yb in zip(ys, ys[1:]):
        seps = sorted({v[0] for v in vl if abs(v[1] - ya) <= 4 and abs(v[2] - yb) <= 4})
        is_bar_band = any(ya - 8 <= (br[1] + br[3]) / 2 <= yb + 8 for br in (sym.get('bars') or []))
        if not seps and not is_bar_band and bands and bands[-1]['seps'] and yb - ya > 60:
            seps = list(bands[-1]['seps'])
            LOG['표 칸 가름을 위 띠에서 물려받음'] += 1
        cols = [x0 - 40] + seps + [x1 + 40]
        cells = [[] for _ in range(len(cols) - 1)]
        for pc in pieces:
            cy = (pc[3] + pc[4]) / 2
            if not (ya - 2 <= cy <= yb + 2):
                continue
            # 낱말마다 칸을 정한다(한 줄 토막이 두 칸에 걸쳐 읽히는 수가 있다)
            cur = None
            for w in pc[5]:
                cx = (w[0] + w[1]) / 2
                k = max(0, min(len(cells) - 1, sum(1 for s in seps if cx > s)))
                if cur is not None and cur[0] == k:
                    cur[1].append(w)
                else:
                    cur = (k, [w], pc[3], pc[4])
                    cells[k].append(cur)
        cells = [[[ws[0][0], ws[-1][1], ' '.join(w[2] for w in ws), ya_, yb_, ws] for _, ws, ya_, yb_ in cell] for cell in cells]
        bands.append({'ya': ya, 'yb': yb, 'seps': seps, 'cells': cells})
    out = []
    i = 0
    nbar = 0
    bars = sym.get('bars') or []
    while i < len(bands):
        b = bands[i]
        if not b['seps']:
            is_bar = any(b['ya'] - 8 <= (br[1] + br[3]) / 2 <= b['yb'] + 8 for br in bars)
            cl = cell_lines(b['cells'][0], p, ALT, no)
            if is_bar and not cl:
                lay = tidy(layer_text(p, x0, x1, b['ya'] + 4, b['yb'] - 4), no)
                if lay:
                    cl = [lay]
                    LOG['표 머리 띠를 글자층에서 받음'] += 1
            for t in cl:
                if is_bar:
                    t = re.sub(r'^(?:[ⅠⅡⅢⅣⅤⅥIVXHKlmn1표피田皿咀]{1,3}\s?[.．,]\s*)', '', t)
                    t = '%s. %s' % (ROMANS[min(nbar, len(ROMANS) - 1)], t)
                    nbar += 1
                    is_bar = False
                out.append(t)
            i += 1
            continue
        j = i
        while j + 1 < len(bands) and bands[j + 1]['seps'] and len(bands[j + 1]['seps']) == len(b['seps']) \
                and all(abs(s1 - s2) <= 12 for s1, s2 in zip(bands[j + 1]['seps'], b['seps'])):
            j += 1
        block = bands[i:j + 1]
        ncol = len(b['seps']) + 1
        if ncol == 2 and b['seps'][0] - x0 < 0.32 * (x1 - x0):
            # 줄별: 왼쪽 칸의 줄 묶음 = 열쇠
            for bd in block:
                left = sorted(bd['cells'][0], key=lambda q: q[3])
                right = sorted(bd['cells'][1], key=lambda q: (q[3], q[0]))
                keys = []
                for pc in left:
                    if keys and pc[3] - keys[-1][-1][3] < 75 and not re.match(r'^\s*\d{1,2}\s?[.．]', pc[2]):
                        keys[-1].append(pc)
                    else:
                        keys.append([pc])
                if not keys:
                    out += cell_lines(right, p, ALT, no)
                    continue
                # 오른쪽 줄은 가장 가까운(위쪽) 열쇠 묶음에 붙는다 — 묶음의 가운데 높이로 가른다
                mids = [(k[0][3] + k[-1][4]) / 2 for k in keys]
                cuts = [bd['ya']] + [(a + b2) / 2 for a, b2 in zip(mids, mids[1:])] + [bd['yb'] + 5]
                first_cut = [min(k[0][3] for k in keys[n:n + 1]) for n in range(len(keys))]
                for n, k in enumerate(keys):
                    lo = bd['ya'] if n == 0 else (keys[n - 1][-1][4] + k[0][3]) / 2
                    hi = bd['yb'] + 5 if n == len(keys) - 1 else (k[-1][4] + keys[n + 1][0][3]) / 2
                    kl = cell_lines(k, p, ALT, no)
                    if kl:
                        key = kl[0]
                        for t in kl[1:]:
                            key = join_rule_join(key, t)
                        out.append(re.sub(r'^(\d{1,2}|[Zz])\s(?=[가-힣甲乙丙丁])', lambda m: ('2' if m.group(1) in 'Zz' else m.group(1)) + '. ', key))
                    out += cell_lines([q for q in right if lo <= (q[3] + q[4]) / 2 < hi], p, ALT, no)
        else:
            for k in range(ncol):
                for bd in block:
                    out += cell_lines(bd['cells'][k], p, ALT, no)
        i = j + 1
    return out


# ── 본문 엮기 ─────────────────────────────────────────────────
H_ROMAN = re.compile(r'^(?:[ⅠⅡⅢⅣⅤⅥⅦⅧ]|[IVXHKlm1]{1,3}|표|피|田|皿|咀|더|Ⅲ)\s?[.．,]\s*\S')
H_NUM = re.compile(r'^\d{1,2}\s?[.．]\s*\S')
H_GA = re.compile(r'^[가나다라마바사아자차카타파하]\s?[.．]\s*\S')
H_PAR = re.compile(r'^\(\s?(?:\d{1,2}|[가나다라마바사아자차카타파하])\s?\)\s*\S')
SECT = re.compile(r'^[\[［\(〔]\s*(?:설\s*문|문\s*제)')
NOTE_HEAD = re.compile('^[0-9]{1,2}[)] *[^ ]')
SENT_END = re.compile(r'[.?!:)\]」』”"’\']\s*$')
ROMANS = 'ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ'


def weave(lines):
    """본문 줄 → [[층, 글, y, 쪽, y1]]. 층: 1(로마) 2(숫자) 3(가나다) 4(괄호) 6(설문 가름) 0(문단).
    제목은 본문보다 내어 쓰여 있고(65픽셀) 짧다. 메모가 왼쪽·오른쪽 어디에 붙느냐에 따라 본문 왼쪽 끝이
    쪽 안에서도 바뀌니, 양쪽 끝은 **가까운 넓은 줄들**에서 잰다(넓은 줄이 없으면 줄마다 제 문단)."""
    out, prev = [], None
    seen_num = False                                 # 이 설문 구간에서 숫자 제목(1. 2.)이 이미 나왔나
    n_roman = 0
    for i, l in enumerate(lines):
        t = l['t']
        near = [q for q in lines[max(0, i - 6):i + 7] if q['p'] == l['p']]
        mw = max(q['x1'] - q['x0'] for q in near)
        wide = [q for q in near if q['x1'] - q['x0'] >= max(480, 0.8 * mw)]
        R = max(q['x1'] for q in wide) if wide else None
        Lw = min(q['x0'] for q in near)
        full_prev = prev is not None and R is not None and prev['x1'] >= R - 60 and prev['p'] == l['p']
        if prev is not None and prev['p'] != l['p']:
            # 쪽이 넘어갈 때: 앞 쪽 마지막 줄이 그 쪽에서 꽉 찬 줄이었나
            pl = [q for q in lines[max(0, i - 7):i] if q['p'] == prev['p']]
            pm = max(q['x1'] - q['x0'] for q in pl)
            pw = [q['x1'] for q in pl if q['x1'] - q['x0'] >= max(480, 0.8 * pm)]
            full_prev = bool(pw) and prev['x1'] >= max(pw) - 60
        lv = 0
        if SECT.match(t) and (l['x1'] - l['x0'] < 900 or re.search(r'관하', t[:24])):
            lv = 6
            seen_num, n_roman = False, 0
        elif l.get('cite'):
            lv = 0
        else:
            short = R is None or l['x1'] < R - 120
            # 내어 쓴 줄인가: 메모가 붙는 쪽이 바뀌면 본문 왼쪽 끝도 바뀌니 **뒤따르는 줄**하고만 견준다
            nxt = [q for q in lines[i + 1:i + 4] if q['p'] == l['p'] and not q.get('cite') and q['x1'] - q['x0'] > 300]
            outd = not any(q['x0'] < l['x0'] - 25 for q in nxt)
            cont = full_prev and not SENT_END.search(prev['t'])
            m = re.match(r'^(\S{1,3}?)\s?[.．,]\s*(?=[가-힣甲乙丙丁戊A-Z「(])', t)
            if not cont and outd and m:
                tok = m.group(1)
                if l['h'] >= 43 and (short or l['x1'] - l['x0'] < 1300) and not re.fullmatch(r'\d{2,}|[가나다라마바사아자차카타파하]', tok) \
                        and (not tok.isdigit() or (l['h'] >= 44 and not seen_num and n_roman == 0 and tok == '1')):
                    lv = 1
                    n_roman += 1
                    seen_num = False
                elif short and H_NUM.match(t) and not re.match(r'^\d{1,2}\s?[.．]\s?\d', t):
                    lv = 2
                    seen_num = True
                elif short and H_GA.match(t):
                    lv = 3
            if lv == 0 and not cont and outd and short and (H_PAR.match(t) or re.match(r'^\d{1,2}\)\s*\S', t)) and l['x1'] - l['x0'] < 1100:
                lv = 4
        if l.get('cite') and out:
            out[-1][1] += ' ' + t                   # 판례 딱지는 앞 줄(제목·문장)에 붙는다
            continue
        # 본문은 메모 상자를 비켜 흐른다 — 상자 옆 줄은 오른쪽 끝에 못 미쳐도 꺾인 줄이다.
        # 그래서 「짧게 끝난 줄」만으로 문단을 가르지 않고, **문장이 끝났을 때**(마침표·닫는 괄호)나 번호·기호로 시작할 때만 가른다.
        new = (prev is None or lv > 0 or out[-1][0] > 0
               or (not full_prev and (SENT_END.search(prev['t']) or MARK.match(t)))
               or (l['p'] == prev['p'] and l['y0'] - prev['y0'] > 150))
        if new:
            out.append([lv, t, l['y0'], l['p'], l['y1']])
        else:
            out[-1][1] = join_rule_join(out[-1][1], t)
            out[-1][4] = l['y1']
        prev = l
    return out


FORCE_START = {802}                           # 사실관계 상자가 낮아(두 줄) 못 잡힌 첫 쪽 — 쪽 그림으로 확인


def case_ranges(SYM, CASES):
    """사례 번호 → (첫 쪽, 끝 쪽). 사례는 늘 새 쪽에서 시작하고 첫 쪽에는 사실관계 상자가 있다 →
    상자가 있는 쪽을 차례대로 사례 1, 2, 3 … 에 맞춘다(옛 자료의 쪽은 262~264 처럼 짐작으로 메운 데가 틀렸다)."""
    starts = sorted({int(p) for p, v in SYM.items() if v.get('fact')} | FORCE_START)
    nos = sorted(int(k) for k in CASES)
    if len(starts) != len(nos):
        WARN.append('사실관계 상자가 있는 쪽 %d개 ≠ 사례 %d개 — 옛 쪽 범위를 쓴다' % (len(starts), len(nos)))
        return {no: tuple(CASES[str(no)]['pdfPages']) for no in nos}
    out = {}
    for i, no in enumerate(nos):
        end = starts[i + 1] - 1 if i + 1 < len(nos) else CASES[str(no)]['pdfPages'][1]
        out[no] = (starts[i], max(starts[i], end))
        old = CASES[str(no)]['pdfPages'][0]
        if abs(old - starts[i]) > 1:
            LOG['옛 자료와 첫 쪽이 2쪽 넘게 다른 사례'] += 1
            WARN.append('사례 %d: 첫 쪽 pdf %d (옛 자료는 %d%s)' % (no, starts[i], old, ' — 짐작' if CASES[str(no)].get('pageGuessed') else ''))
    return out


RANGES = {}


# ── 책 → 사례 ─────────────────────────────────────────────────
def parse_case(no, W, ALT, SYM, CASES):
    CUR['no'] = no
    c = CASES[str(no)]
    if not RANGES:
        RANGES.update(case_ranges(SYM, CASES))
    p0, p1 = RANGES[no]
    c = dict(c, pdfPages=[p0, p1])
    items = []                                       # (쪽, y, 종류, 내용)
    for p in range(p0, p1 + 1):
        ps = str(p)
        sym = SYM.get(ps) or {}
        rows = [r for r in W.get(ps, []) if r[2].strip() and r[5]]
        rows = [r for r in rows if not (r[3] > 2850 and re.fullmatch(r'[\d\s]{1,5}', r[2].strip()))]      # 쪽 번호
        top = 0
        if p == p0:
            f = sym.get('fact')
            if f:
                top = f[3]
            else:
                cand = [l[0] for l in (sym.get('hl') or []) if l[0] > 600]
                cand += [r[3] for r in rows if r[3] > 600 and (SECT.match(r[2].strip()) or (r[4] - r[3] >= 43 and H_ROMAN.match(r[2].strip())))]
                top = min(cand) - 12 if cand else 520
                WARN.append('사례 %d (pdf %d): 사실관계 상자를 못 찾아 답안 시작(y %d)을 표·제목으로 잡음' % (no, p, top))
        rows = [r for r in rows if (r[3] + r[4]) / 2 > top]
        tabs = tables_of(sym, rows)
        body, memos, tab = split_rows(rows, sym, tabs)
        for k, tb in enumerate(tabs):
            ls = table_lines(tb, tab.get(k, []), sym, p, ALT, no)
            if ls:
                items.append((p, tb[0], 'table', ls))
        for k, pcs in memos.items():
            pcs.sort(key=lambda q: (q[3], q[0]))
            box = (sym.get('memo') or [])[k]
            txt = ''
            for pc in pcs:
                t = tidy(piece_text(p, pc[0], pc[1], pc[3], pc[4], pc[2], ALT), no)
                txt = t if not txt else join_rule_join(txt, t)
            if txt:
                items.append((p, box[1], 'memo', txt))
        lines = []
        for pc in sorted(body, key=lambda q: (q[3], q[0])):
            if pc[4] - pc[3] < 20 and len(pc[2]) < 4:
                continue                              # 점·선 자국
            h = pc[4] - pc[3]
            cite = None
            if h <= 30 and re.search(r'\d{3}', pc[2]) and pc[1] - pc[0] < 420:
                # 작은 글씨 토막이 통째로 판례 딱지
                cite = read_cite(p, pc[0], pc[3], pc[1], pc[4], '사례 %d' % no)
                if cite:
                    lines.append({'p': p, 'x0': pc[0], 'x1': pc[1], 'y0': pc[3] - 8, 'y1': pc[4], 'h': 40, 't': cite, 'raw': pc[2], 'cite': True})
                    continue
            x1 = pc[1]
            ocr = pc[2]
            if h > 30 and TAIL.match(pc[5][-1][2]):
                # 마지막 낱말에 딱지가 붙어 읽혔다(「없다.200자42310」) — 키 작은 글자가 시작하는 데서 가른다
                w = pc[5][-1]
                sx = small_tail(p, w[0], w[1], pc[3], pc[4])
                if sx is not None:
                    cite = read_cite(p, sx, pc[3], w[1], pc[4], '사례 %d' % no)
                    if cite:
                        x1 = sx - 2
                        ocr = ' '.join([q[2] for q in pc[5][:-1]] + [TAIL.match(w[2]).group(1)])
            t = tidy(piece_text(p, pc[0], x1, pc[3], pc[4], ocr, ALT), no)
            if cite:
                t = (t + ' ' + cite).strip()
            if t:
                lines.append({'p': p, 'x0': pc[0], 'x1': pc[1], 'y0': pc[3], 'y1': pc[4], 'h': h, 't': t, 'raw': pc[2]})
        # 쪽 아래 각주: 작은 글씨로 「1) …」 — 그 줄부터 쪽 끝까지
        k = next((k for k, l in enumerate(lines) if l['h'] <= 36 and l['y0'] > 2300 and NOTE_HEAD.match(l['t'])
                  and (k == 0 or l['y0'] - lines[k - 1]['y0'] >= 95) and all(q['h'] <= 36 for q in lines[k:])), None)
        if k is not None:
            note = ''
            for l in lines[k:]:
                note = l['t'] if not note else join_rule_join(note, l['t'])
            items.append((p, 10 ** 6, 'note', note))
            LOG['쪽 아래 각주'] += 1
            lines = lines[:k]
        # 같은 높이에 놓인 토막(제목 + 두문자 딱지)은 한 줄로
        merged = []
        for l in lines:
            if (merged and not l.get('cite') and l['h'] <= 32 and l['x1'] - l['x0'] < 260 and abs(l['y0'] - merged[-1]['y0']) < 24
                    and l['x0'] > merged[-1]['x1'] and not re.search(r'\d', l['raw'])
                    and re.match(r'^(?:\S{1,3}\s?[.．]|\d{1,2}\)|\(\S\))', merged[-1]['t'])):
                fixed = TAG_TEXT.get('%d:%d' % (p, l['y0'] // 10 * 10 + l['x0'] // 100))
                if fixed is not None:                    # 쪽 그림을 보고 적어 둔 글(배점·두문자·곁말) — 제목 줄에 붙인다
                    m = merged[-1]
                    m['t'] += fixed                      # 줄 너비(x1)는 그대로 둔다 — 넓어지면 weave 가 제목으로 안 본다
                    LOG['제목 옆 작은 글씨를 쪽 그림대로 붙임'] += 1
                    continue
                TAGS.append({'no': no, 'p': p, 'box': [l['x0'], l['y0'], l['x1'], l['y1']], 'ocr': l['raw'], 'after': merged[-1]['t'][:30]})
                LOG['제목 옆 두문자 딱지를 떼어 둠'] += 1
                continue
            if merged and not l.get('cite') and not merged[-1].get('cite') and abs(l['y0'] - merged[-1]['y0']) < 18 and l['x0'] > merged[-1]['x1']:
                m = merged[-1]
                m['t'] += ' ' + l['t']; m['x1'] = l['x1']
            else:
                merged.append(l)
        for lv, t, y, pp, y1 in weave(merged):
            items.append((pp, y, 'head' if lv else 'para', (lv, t)))
    return c, items


ROMAN = 'ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ'
EXACT = {'II': 2, 'III': 3, 'IV': 4, 'VI': 6, 'VII': 7, 'VIII': 8, 'IX': 9}        # 또렷이 읽힌 로마 숫자(영문자)
ROMAN_GUESS = {'I': 1, 'i': 1, 'L': 1, 'l': 1, '1': 1, 'n': 2, 'H': 2, '표': 2, 'll': 2, 'Il': 2, 'lI': 2, 'ii': 2, 'D': 2,
               'm': 3, 'in': 3, 'M': 3, 'iii': 3, '皿': 3, '田': 3, 'N': 4, 'iv': 4, 'V': 5, 'v': 5, 'vi': 6}
AMBIG = ('m', 'n', 'H', 'in', 'M', 'N', '표', 'D', 'L')
STRONG = {'K': 2, 'H': 2, 'D': 2, '표': 2, 'll': 2, 'Il': 2, 'lI': 2, 'ii': 2, 'm': 3, 'M': 3, 'in': 3, 'iii': 3, '皿': 3}   # 쪽 그림 여러 곳에서 확인
ILIKE = ('I', 'i', 'l', '1', 'L')
HEAD_GARB = re.compile(r'^(I{1,3}|IV|VI{0,3}|IX|i|L|n|H|표|m|in|M|N|D)\s?[.．]\s?(?=[가-힣甲乙丙丁戊A-Za-z0-9])')
FIRST = re.compile(r'^(?:논점|쟁점|문제)의\s?(?:정리|소재)|^사안의\s?쟁점')
RESET = re.compile(r'^\[(?:설문|문제|문)\s?\(?\d')
SECT_LINE = re.compile(r'^\[(설문|문제|문)\s?(\(?\d\)?)\s?[.．]?[\]］]?\s?(?:에|메|어I|어l)\s?[관대간]\s?\S{1,3}?(?=[\]］(]|\s*$|\s+-)(?:[\]］]\s?(?:M[\]］])?)?\s*(.*)$')


def fix_sect(ln):
    """설문 머리줄이 「[문 2.어I 관하몌(10점)」「[문 3.메 관하며］(10점)」처럼 읽힌 것 → 「[문 2.에 관하여] (10점)」."""
    m = SECT_LINE.match(ln)
    if not m:
        return ln
    num = m.group(2) if '(' in m.group(2) else m.group(2) + '.'
    return ('[%s %s에 관하여] %s' % (m.group(1), num, m.group(3))).strip()


def fix_heads(txt, no):
    """큰 제목의 로마 숫자를 한데서 매긴다.
    · render 가 「못 읽은 번호」로 표시해 둔 제목(\\x04읽힌 글\\x04제목)과, 제목으로 안 잡힌 줄의 「m.」「n.」「IV.」를 함께 본다.
    · 번호는 설문 가름·사례풀이 구조 상자에서 새로 시작한다(예전에는 설문이 바뀌어도 Ⅵ·Ⅶ 로 이어 매겼다).
    · 또렷한 영문 로마 숫자(IV·VI)는 그대로, 흐린 것은 「앞 번호 + 1」과 「뒤에 또렷이 읽힌 번호」로 맞춘다.
    · 「결본·결된」→ 결론, 「결론2점)」→ 「결론 (2점)」."""
    lines = txt.split('\n')
    info = []
    for ln in lines:
        m = re.match(r'^([Ⅰ-Ⅹ])\s?[.．]', ln)
        if m:
            info.append(('u', ROMAN.index(m.group(1)) + 1))
            continue
        m = re.match(r'^\x04(.*?)\x04(.*)$', ln)
        if m:
            info.append(('x', m.group(1), m.group(2)))
            continue
        g = HEAD_GARB.match(ln)
        if g and (len(ln) < 140 or g.group(1) in EXACT):
            info.append(('g', g.group(1), ln[g.end():]))
            continue
        info.append(None)

    def next_head(i):
        """다음 큰 제목(메모 상자 안은 건너뛰고, 구간이 바뀌면 없음)."""
        skip = False
        for j in range(i + 1, len(lines)):
            if lines[j].startswith('▣ 메모'):
                skip = True
                continue
            if skip:
                skip = lines[j] != ''
                continue
            if lines[j].startswith('▣ ') or RESET.match(lines[j]):
                return None
            if info[j]:
                return info[j]
        return None

    def settle(v, prev):
        """또렷이 읽힌 번호 v 를 앞 번호와 견준다 — Ⅲ 다음의 Ⅵ 는 Ⅳ 를 뒤집어 읽은 것, 같은 번호가 거듭 나오면 다음 번호."""
        if v == 6 and prev == 3:
            return 4
        if v == prev and v > 1:
            return prev + 1
        return v

    out, prev, box, memo, held = [], 0, False, False, 0
    for i, ln in enumerate(lines):
        if ln.startswith('▣ 메모'):
            memo, held = True, prev                 # 메모 상자는 답안 한가운데 끼어 있다 — 번호를 끊지 않는다
        elif memo and ln == '':
            memo, prev = False, held
        elif ln.startswith('▣ '):
            box, prev = True, 0
        elif box and ln == '':
            box, prev = False, 0
        elif RESET.match(ln):
            prev = 0
        it = info[i]
        if memo:
            it = None
        if it and it[0] == 'u':
            k = settle(it[1], prev) if not box else it[1]
            if k != it[1]:
                ln = ROMAN[k - 1] + ln[1:]
                LOG['읽힌 큰 제목 번호를 앞 번호에 맞춤(Ⅵ→Ⅳ·거듭 나온 번호)'] += 1
            prev = k
        elif it:
            # 쪽 그림으로 확인한 읽힘새: Ⅱ → n·H·K·D·표·I, Ⅲ → m·M·in·n, Ⅳ → IV·VI. 「n」「I」는 둘 다로 읽히니 차례로만 매긴다.
            tok, rest = it[1], it[2]
            g = STRONG.get(tok)
            nh = next_head(i)
            sm = re.match(r'^설문\s?(\d)\s?[.．]?\s?에\s?관', rest)
            if it[0] == 'x' and FIRST.match(rest):
                k = 1
            elif it[0] == 'x' and sm:
                k = int(sm.group(1))
            elif tok in EXACT:
                k = settle(EXACT[tok], prev)
            elif g:
                k = g if g > prev else prev + 1
            elif tok in ('V', 'v'):
                k = 5 if (prev in (3, 4) or (nh and (nh[1] == 6 or nh[1] == 'VI'))) else prev + 1
            elif tok in ILIKE and rest.startswith('결론') and nh and nh[0] != 'u' and nh[2].startswith('논거'):
                k = 1                                        # 「Ⅰ. 결론 / Ⅱ. 논거」로 여는 답안
            else:
                k = prev + 1
            if it[0] == 'g' and not (tok in EXACT or tok in ILIKE or tok in STRONG or tok in ('V', 'v') or (tok in AMBIG and prev >= 1)):
                k = None                                     # 제목으로 안 잡힌 줄은 번호로 볼 근거가 있을 때만
            if it[0] == 'g' and tok in ('V', 'v') and not (prev in (3, 4)):
                k = None
            if k:
                ln = ROMAN[min(k, 10) - 1] + '. ' + rest
                prev = k
                LOG['큰 제목의 로마 숫자를 되찾음' if it[0] == 'g' else '못 읽은 큰 제목 번호를 앞뒤로 맞춤'] += 1
        ln = ln.replace('\x04', '')
        ln = re.sub(r'^([Ⅰ-Ⅹ]\. )결[본된](?=\s|\(|$|\d)', r'\1결론', ln)
        ln = re.sub(r'(?<=[가-힣])\s?(\+?\d{1,2}점)\)$', r' (\1)', ln)
        out.append(ln)
    return clean_marks('\n'.join(out))


def clean_marks(t):
    """책 어디서나 같은 꼴로 틀리는 것 — 쪽 그림 여러 곳에서 확인한 것만."""
    t = '\n'.join(fix_sect(ln) if ln.startswith('[') else ln for ln in t.split('\n'))
    # 여는 괄호가 「〈」「{」로 읽힌 것: 닫는 쪽이 「)」이고 그 사이에 다른 괄호가 없을 때만
    t = re.sub(r'[｛{＜〈](?=[^(){}｛｝＜＞〈〉\[\]［］\n]{1,40}\))', '(', t)
    t = re.sub(r'\(\s+(\+?\d{1,2}점\))', r'(\1', t)
    t = re.sub(r'\((?:io|IO|lo|1o|lO)점\)', '(10점)', t)
    t = re.sub(r'([甲乙丙丁戊])[차자잔]분(?=[\s(에을은이의과만])', r'\1지분', t)
    t = re.sub(r'제3지(?=[에가는를의와])', '제3자', t)
    t = re.sub(r'([①-⑳])(?=[가-힣A-Z甲乙丙丁戊])', r'\1 ', t)
    t = t.replace('(전) (전합', '(전합')
    # 작은 글씨(메모 상자)에서 「제」를 「저」로 읽은 것: 뒤가 조·항·호 숫자거나 「제3채무자」 꼴일 때만
    t = re.sub(r'저(\d{1,4}(?:조|항|호))', r'제\1', t)
    t = re.sub(r'저[|l1]?([1-3])(?=양도담보|매수인|채무자|취득자|순위)', r'제\1', t)
    t = re.sub(r'저[B8]자(?=이의|에게|가 |를 |의 )', '제3자', t)
    # 乙을 6·2 로 읽은 것(37곳 모두 그랬다): 낱말 첫머리에 홀로 서고 바로 조사가 붙을 때만
    t = re.sub(r'(?<![\d.,·~\-/(제금약총각만천억원월일년])(?:^|(?<=[\s(「『\'"‘“,]))[62]'
               r'(?=(?:의|에게서|에게|에 대한|에 대하여|로부터|과|은|이|을)[\s,.)])', '乙', t, flags=re.M)
    return t


ORPHAN = re.compile(r'^(\d{1,2}|[가-하]|[ⅠⅡⅢⅣⅤⅥ])\s?\.$')
TITLE_OK = re.compile(r'^[가-힣A-Za-z甲乙丙丁戊己]')


def late_marks(t):
    """손 교정(HANDFIX·MEMOFIX) 뒤에 하는 일괄 교정 — 표·본문 어디서나 같은 꼴로 틀리는 것(2026-11-19, 전수 확인).
    · 제목 글과 번호가 두 줄로 갈려 「요건 검토 / 1.」로 놓인 것(178곳) → 「1. 요건 검토」
    · 「2 피고의 항변」처럼 번호 뒤 점이 빠진 줄(120곳)"""
    L = t.split('\n')
    out, mode = [], 'b'
    for ln in L:
        if ln.startswith('▣ 사례풀이 구조'):
            mode = 't'
        elif not ln.strip():
            mode = 'b'
        m = ORPHAN.match(ln.strip())
        if m and out and out[-1].strip() and len(out[-1]) < 70 and TITLE_OK.match(out[-1]) \
                and not re.search(r'[다함음임됨][.]$', out[-1]) and not out[-1].startswith('▣'):
            title = out.pop()
            if mode == 'b' and out and out[-1].strip() and m.group(1)[0] not in 'ⅠⅡⅢⅣⅤⅥ가나다라마바사아자차카타파하':
                out.append('')
            out.append('%s. %s' % (m.group(1), title))
            continue
        out.append(ln)
    t = '\n'.join(out)
    t = re.sub(r'^([1-9]) (?=[가-힣甲乙丙丁戊A-Z])', r'\1. ', t, flags=re.M)
    t = t.replace('소아등', '소이등')
    t = re.sub(r'부당아\s?득|부당이 득', '부당이득', t)
    t = t.replace('힝', '항')
    t = re.sub(r'겨약|계익', '계약', t)
    t = re.sub(r'으해', '의해', t)
    t = re.sub(r'으한', '의한', t)
    t = re.sub(r'저[|Il!](?=\d)', '제', t)
    t = re.sub(r'시안(?=에서|은 |의 |에 |을 |포섭)', '사안', t)
    t = re.sub(r'사인(?=에서|에 |포섭)', '사안', t)
    t = t.replace('찬생', '친생').replace('인자청구', '인지청구')
    t = re.sub(r'\s?\.\s?[\'‘’•]\s?\.\s?', ' ∴ ', t)        # ∴ 를 「.'.」「.•.」로 읽은 것
    t = re.sub(r'(?m)^ ∴ ', '∴ ', t)
    return t


POST, PRE = False, {}
PRE_F = os.path.join(KEEP, 'park_pre.json')      # 번호 매기기 앞 단계의 글(--post 로 다시 씀)
FIXPROB = {76, 262, 263, 264}      # 사이트의 problemText 가 그 사례 것이 아니던 것(답안·메모 토막이 들어 있었다)


def build_problem(no, W, ALT, SYM):
    """사례 첫 쪽의 사실관계 상자 → 문제 글(사실관계 + 설문). 「〈사실관계〉」「〈문제〉」 표지는 뗀다."""
    CUR['no'] = no
    p0 = RANGES[no][0]
    f = (SYM.get(str(p0)) or {}).get('fact')
    rows = sorted([r for r in W.get(str(p0), []) if r[2].strip() and r[5] and f[1] - 4 <= (r[3] + r[4]) / 2 <= f[3] + 4],
                  key=lambda r: (r[3], r[0]))
    lines = []
    for r in rows:
        x1, ocr, cite = r[1], r[2], None
        w = r[5][-1]
        m = re.match(r'^(.*?[가-힣][?.)]?)([^가-힣\s?.,)]\S{2,})$', w[2])
        if m and r[4] - r[3] > 30:
            sx = small_tail(p0, w[0], w[1], r[3], r[4])
            if sx is not None:
                cite = read_cite(p0, sx, r[3], w[1], r[4], '사례 %d 문제' % no)
                x1 = sx - 2
                ocr = ' '.join([q[2] for q in r[5][:-1]] + [m.group(1)])
                LOG['문제 끝의 판례 딱지·각주 번호를 뗌'] += 1
        t = tidy(piece_text(p0, r[0], x1, r[3], r[4], ocr, ALT), no)
        if cite:
            t = (t + ' ' + cite).strip()
        if not t or re.fullmatch(r'[〈<(\[]\s*(?:사\s*실\s*관\s*[계겨게]|문\s*[제저])\s*[〉>)\]]?', t):
            lines.append(None)                                  # 표지 자리 = 문단 가름
            continue
        lines.append({'x0': r[0], 'x1': r[1], 'y0': r[3], 't': t})
    real = [l for l in lines if l]
    if not real:
        return ''
    R = max(l['x1'] for l in real)
    ds = [b['y0'] - a['y0'] for a, b in zip(real, real[1:]) if 20 < b['y0'] - a['y0'] < 90]
    pitch = statistics.median(ds) if ds else 64
    out, prev, brk = [], None, True
    for l in lines:
        if l is None:
            brk = True
            continue
        new = brk or prev is None or prev['x1'] < R - 80 or l['y0'] - prev['y0'] > 1.18 * pitch or re.match(r'^\(\s?\d{1,2}\s?\)|^\d{1,2}\s?[.．]\s?[가-힣甲乙丙丁A-Z]', l['t'])
        if new:
            out.append(l['t'])
        else:
            out[-1] = join_rule_join(out[-1], l['t'])
        prev, brk = l, False
    return '\n'.join(out)


def safe_write(path, text):
    """쓰기가 가끔 「Invalid argument」로 튕긴다(다른 프로그램이 파일을 잠깐 잡고 있을 때) — 조금 쉬었다 다시."""
    import time
    for k in range(8):
        try:
            io.open(path, 'w', encoding='utf-8', newline='').write(text)
            return
        except OSError:
            time.sleep(0.6)
    io.open(path, 'w', encoding='utf-8', newline='').write(text)


def dump_like(raw, d):
    """파일의 원래 꼴(들여쓰기·구분자)을 지켜 적는다."""
    m = re.match(r'^\{\r?\n([ \t]+)', raw)
    if m:
        body = json.dumps(d, ensure_ascii=False, indent=len(m.group(1)))
    elif re.search(r'": |", "', raw[:3000]):
        body = json.dumps(d, ensure_ascii=False)
    else:
        body = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    return body + ('\n' if raw.endswith('\n') else '')


def render(c, items):
    """자리 차례(쪽, 높이)대로 늘어놓되, 메모는 그 옆 문단이 끝난 뒤에 둔다."""
    notes = [it[3] for it in items if it[2] == 'note']
    items = sorted((it for it in items if it[2] != 'note'), key=lambda it: (it[0], it[1], 0 if it[2] != 'memo' else 1))
    out, pend, n1, nsect = [], [], 0, 0

    def flush(upto=None):
        nonlocal pend
        keep = []
        for it in pend:
            if upto is None or (it[0], it[1]) < upto:
                if out and out[-1] != '':
                    out.append('')
                out.append('▣ 메모')
                out.append(it[3])
                out.append('')
            else:
                keep.append(it)
        pend = keep

    for it in items:
        p, y, kind, v = it
        if kind == 'memo':
            pend.append(it)
            continue
        flush((p, y - 30))
        if kind == 'table':
            if out and out[-1] != '':
                out.append('')
            out.append('▣ 사례풀이 구조')
            out += v
            out.append('')
            continue
        lv, t = v
        if lv == 6:
            nsect += 1
            n1 = 0
            m = re.search(r'(설\s*문|문\s*제)\s*(.*?)\s*[에메]\s*관하\S{0,2}\s*(.*)$', t)
            kind = re.sub(r'\s', '', m.group(1)) if m else '설문'
            inner = m.group(2).strip() if m else ''
            tail = re.sub(r'^[\]］\)〕]\s*', '', m.group(3)).strip() if m else ''
            inner = re.sub(r'\(\s*(?:기|7|z|Z)\s*\)?', '(2)', inner)
            if not re.search(r'\d', inner):
                inner = '(%d)' % nsect if kind == '설문' else '%d.' % nsect
            if out and out[-1] != '':
                out.append('')
            out.append(('[%s %s에 관하여] %s' % (kind, inner, tail)).strip())
            continue
        if lv == 1:
            m = re.match(r'^(\S{1,3}?)\s?[.．,]\s*(.*)$', t)
            if m:
                seen = m.group(1)
                # 번호를 못 읽은 제목은 표시만 해 둔다 — fix_heads 가 앞뒤 제목과 맞춰 매긴다
                t = '%s. %s' % (seen, m.group(2)) if seen in ROMANS else '\x04%s\x04%s' % (seen, m.group(2))
        if lv in (1, 2) and out and out[-1] != '':
            out.append('')
        out.append(t)
    flush()
    while out and out[-1] == '':
        out.pop()
    if notes:
        out += ['', '〈각주〉'] + notes
    return '\n'.join(out)


def grams(t, k=5):
    t = re.sub(r'[^가-힣0-9]', '', t)
    return {t[i:i + k] for i in range(max(0, len(t) - k + 1))}


def hand_fix(no, txt):
    """엮어 둔 글(번호 매기기 앞)에 큰 제목 번호·손 교정·일괄 교정을 차례로 건다 — 사례 하나의 답안 글이 된다."""
    txt = fix_heads(txt, no)
    for wrong, right in HANDFIX.get(no, []):         # 쪽 그림으로 확인한 손 교정(park_fix.py)
        if txt.count(wrong) == 0:
            miss('FIX', no, wrong, '사례 %d 손 교정 자리가 0곳: %s' % (no, wrong[:30]))
        elif txt.count(wrong) != 1:
            WARN.append('사례 %d 손 교정 자리가 %d곳: %s' % (no, txt.count(wrong), wrong[:30]))
        txt = txt.replace(wrong, right)
    if MEMOFIX.get(no):                              # 메모 상자 글을 쪽 그림대로(park_memofix.py) — 줄 전체를 바꾼다
        L = txt.split('\n')
        for wrong, right in MEMOFIX[no]:
            k = [i for i, l in enumerate(L) if l == wrong]
            if not k and right not in L:
                miss('MEMO', no, wrong, '사례 %d 메모 교정 줄이 없음: %s' % (no, wrong[:30]))
            for i in k:
                L[i] = right
        txt = '\n'.join(L)
    txt = late_marks(txt)
    if TABFIX.get(no):                               # 사례풀이 구조 표를 쪽 그림대로(park_tabfix.py) — 표 하나를 통째로 바꾼다
        L = txt.split('\n')
        for oldb, newb, merge in TABFIX[no]:
            k = next((i for i in range(len(L)) if L[i].startswith('▣ 사례풀이 구조') and L[i + 1:i + 1 + len(oldb)] == oldb
                      and (i + 1 + len(oldb) >= len(L) or not L[i + 1 + len(oldb)].strip())), None)
            if k is None:
                if not any(L[i].startswith('▣ 사례풀이 구조') and L[i + 1:i + 1 + len(newb)] == newb for i in range(len(L))):
                    miss('TAB', no, '\n'.join(oldb), '사례 %d 표 교정 자리가 없음: %s' % (no, oldb[0][:30]))
                continue
            end = k + 1 + len(oldb)
            for _ in range(int(merge)):
                # 표 가운데가 표로 안 잡혀 본문으로 흘러간 것: 다음 표(끝 줄)까지를 이 표 하나로 바꾼다(merge = 삼킬 표 수)
                j = next((i for i in range(end, len(L)) if L[i].startswith('▣ 사례풀이 구조')), None)
                if j is None:
                    WARN.append('사례 %d 표 합치기: 다음 표가 없음' % no)
                    break
                end = j + 1
                while end < len(L) and L[end].strip():
                    end += 1
            L[k + 1:end] = newb
        txt = '\n'.join(L)
    for a, b, new in RANGEFIX.get(no, []):           # 구간 통째 교체(park_fix.RANGEFIX) — 맨 마지막
        L = txt.split('\n')
        i = next((k for k, l in enumerate(L) if l.startswith(a)), None)
        if i is None:
            j = None
        elif b == '':                                # 끝 머리를 비우면 글 끝까지
            j = len(L)
        else:
            j = next((k for k in range(i + 1, len(L)) if L[k].startswith(b)), None)
        if j is None:
            miss('RANGE', no, a, '사례 %d 구간 교정 자리가 없음: %s ~ %s' % (no, a, b))
            continue
        L[i:j] = new.split('\n')
        txt = '\n'.join(L)
    for wrong, right in ALLFIX.get(no, []):           # 사례 안에서 되풀이되는 같은 오독 — 전부 바꾼다(park_bodyfix.ALL)
        if wrong not in txt:
            miss('ALL', no, wrong, '사례 %d 일괄 교정 자리가 없음: %s' % (no, wrong))
        txt = txt.replace(wrong, right)
    # 맨 끝 일괄 교정(표·메모 교정 뒤에 해야 TABFIX 의 「지금 줄」과 어긋나지 않는다): 「제」를 「저」로, 3을 B로 읽은 것
    txt = re.sub(r'저B(\d{2}조)', r'제3\1', txt)
    txt = re.sub(r'저1?3자(?=[가-힣\s,.)(])', '제3자', txt)
    txt = re.sub(r'저B(?=자|채무자|취득자|조|항|호)', '제3', txt)
    txt = re.sub(r'저1?([12])문', r'제\1문', txt)
    txt = re.sub(r'저[1lI|【［\[］\]]\s?(\d{3,4}조)', r'제\1', txt)
    if SEAL.get(no) and '--noseal' not in sys.argv:  # 확정 본문에 맞추는 줄 교정(park_sealfix.SEAL) — 맨 끝. 줄 묶음이 꼭 한 번 나와야 한다
        L = txt.split('\n')
        for oldb, newb in SEAL[no]:
            oldb, newb = list(oldb), list(newb)
            k = [i for i in range(len(L) - len(oldb) + 1) if L[i:i + len(oldb)] == oldb]
            if len(k) != 1:
                WARN.append('사례 %d 맞춤 교정 자리가 %d곳: %s' % (no, len(k), oldb[0][:30]))
                continue
            L[k[0]:k[0] + len(oldb)] = newb
        txt = '\n'.join(L)
    return txt


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    global POST, PRE
    POST = '--reread' not in sys.argv              # 기본은 엮어 둔 글에서. --post 는 옛 이름(있어도 같다)
    if not POST and '--write' in sys.argv:
        sys.exit('--reread 는 사이트 데이터를 쓰지 않는다. 다시 읽은 글은 park_reread.json 으로만 남긴다')
    if not POST and READERS:
        sys.exit('쪽을 읽는 모듈이 없다(%s) — --reread 는 스캔이 있는 PC 에서만 된다' % READERS)
    if POST and '--prob' in sys.argv:
        sys.exit('--prob(문제 글 다시 세우기)는 쪽을 읽어야 한다 — 지금은 막아 둔다. 문제 글은 park_bodyfix.PROB 로 고친다')
    W, ALT, SYM, CASES = load(POST)
    which = sys.argv[1]
    write = '--write' in sys.argv
    nos = sorted(int(k) for k in CASES) if which == 'all' else [int(which)]
    K = None
    if not POST:
        C.V = C.vocab()
        K = casenum.known()
    PRE = json.load(io.open(PRE_F, encoding='utf-8')) if POST else {}
    clog, conf_log, full, cover = [], {}, [], []
    answers, fixed, changed = {}, {}, []
    PIPE = PATS = None
    if write:
        import importlib
        sys.path.insert(0, os.path.join(CASE, 'pipeline', 'scripts'))
        PIPE = importlib.import_module('build_parkss_민사법')
        PATS, _ = PIPE.issue_matcher()
    for no in nos:
        c = CASES[str(no)]
        if not RANGES:
            RANGES.update(case_ranges(SYM, CASES))
        if not all((POST or str(p) in W) and str(p) in SYM for p in range(RANGES[no][0], RANGES[no][1] + 1)):
            if which != 'all':
                print('낱말 상자 스캔이 아직 이 쪽에 닿지 않았다', c['pdfPages'])
            continue
        f = os.path.join(DATA, '민사법_박승수_%03d_사례.json' % no)
        raw = io.open(f, encoding='utf-8', newline='').read()
        d = json.loads(raw)
        if POST:
            # 쪽 읽기·엮기는 건너뛰고(8분) 지난번에 엮어 둔 글에서 번호 매기기·손 교정만 다시 한다
            c = dict(c, pdfPages=list(RANGES[no]))
            txt = PRE[str(no)]
        else:
            c, items = parse_case(no, W, ALT, SYM, CASES)
            txt = render(c, items)
            txt = casenum.fix(txt, K, clog, '사례 %d' % no)
            confuse.KEEP = {'금괴', '중상', '중상해'} | set(re.findall('[가-힣]{2,}', d.get('problemText') or ''))
            txt = confuse.fix(txt, conf_log)
            PRE[str(no)] = txt
        txt = hand_fix(no, txt)
        old = next((a for a in d.get('casebookAnswers') or [] if a.get('author') == '박승수'), None)
        if old:
            og, ng = grams(old['answerText']), grams(txt)
            cover.append((len(og & ng) / max(1, len(og)), no, len(old['answerText']), len(txt)))
        full.append('━━ 사례 %d · %s · pdf %d~%d\n%s\n' % (no, c['title'], c['pdfPages'][0], c['pdfPages'][1], txt))
        if which != 'all':
            print(full[-1])
        newprob = None
        if no in FIXPROB and '--prob' in sys.argv:       # 문제 글은 한 번 세운 것을 지킨다 — 다시 세울 때만 --prob
            newprob = build_problem(no, W, ALT, SYM)
            full.append('   ── 사례 %d 문제(다시 세움)\n%s\n' % (no, newprob))
        answers[no] = (txt, newprob)
        if old is not None and old['answerText'] != txt:
            changed.append(no)
        if write and old is not None:
            # QADD 로 덧붙인 설문은 PROB 가 건드리지 않는다 — 다시 빌드하면 '=' 짝이 덧붙인 설문을 첫 설문 글로 덮었다(78·157)
            qadd_key = {(q['no'], q['ask']) for q in QADD.get(no, [])}
            for item in PROBFIX.get(no, []):                 # 문제 글 손 교정(park_bodyfix.PROB) — 지금 글이 있을 때만
                wrong, right = item[0], item[1]
                only_prob = len(item) > 2 and item[2] == 'p'  # 셋째 칸 'p' = 문제 글에만(설문엔 걸지 않음)
                whole_ask = len(item) > 2 and item[2] == '='  # 셋째 칸 '=' = 설문 칸이 통째로 이 글일 때만(문제 글엔 걸지 않음)
                if whole_ask:
                    for q in (d.get('questions') or []) + [q for g in d.get('groups') or [] for q in g.get('questions') or []]:
                        if q.get('ask') == wrong and (q.get('no'), q.get('ask')) not in qadd_key:
                            q['ask'] = right
                            if len(item) > 3:                # 넷째 칸 = 배점(설문 자리가 뒤바뀌어 배점도 틀렸을 때, 29)
                                q['points'] = item[3]
                    continue
                if wrong in (d.get('problemText') or '') and not (wrong in right and right in d['problemText']):
                    d['problemText'] = d['problemText'].replace(wrong, right)
                # 설문(ask)은 문제 글과 따로 본다 — 문제 글은 앞의 교정이 이미 고쳤어도 설문엔 남아 있을 수 있다(175)
                for q in [] if only_prob else (d.get('questions') or []) + [q for g in d.get('groups') or [] for q in g.get('questions') or []]:
                    # 바른 글이 지금 글을 품을 때만(덧붙이는 교정) 이미 고친 설문을 다시 고치지 않게 막는다
                    if q.get('ask') and wrong in q['ask'] and not (wrong in right and right in q['ask']) \
                            and (q.get('no'), q.get('ask')) not in qadd_key:
                        q['ask'] = q['ask'].replace(wrong, right)
            if QADD.get(no) and isinstance(d.get('questions'), list):   # 같은 no 가 없을 때만 덧붙인다
                have = {q.get('no') for q in d['questions']}
                for q in QADD[no]:
                    if q['no'] not in have:
                        d['questions'].append(dict(q))
                d['questions'].sort(key=lambda q: q.get('no') or 0)
                gs = d.get('groups') or []
                if gs:                                       # 묶음(groups)에도 같은 꼴로 한 칸씩 — 머리말은 앞 묶음 key 를 따른다
                    pre = re.sub(r'\d+$', '', gs[0].get('key') or '')
                    gno = {q.get('no') for g in gs for q in g.get('questions') or []}
                    for q in QADD[no]:
                        if q['no'] not in gno:
                            k = '%s%d' % (pre, q['no'])
                            gs.append({'key': k, 'label': k, 'questions': [dict(q)], 'points': q.get('points')})
            old['answerText'] = txt
            if 'casebookChars' in d:
                d['casebookChars'] = sum(len(a.get('answerText') or '') for a in d['casebookAnswers'])
            if newprob:
                d['problemText'] = newprob
                qs, guessed = PIPE.questions_of({'problemText': newprob, 'answerText': txt, 'outlineText': ''})
                d['questions'] = qs
                d['groups'] = [{'key': '문%d' % q['no'], 'label': '문%d' % q['no'], 'questions': [q], 'points': q['points'] or 0} for q in qs]
                flat = re.sub(r'[\s·]', '', newprob + txt)
                iids = []
                for key, iid in PATS:
                    if iid not in iids and key in flat:
                        iids.append(iid)
                    if len(iids) >= PIPE.MAX_ISSUES:
                        break
                d['issueIds'] = iids
                fixed[no] = (qs, guessed, iids, newprob)
            safe_write(f, dump_like(raw, d))
    if which == 'all':
        io.open(os.path.join(OUT, 'park.txt'), 'w', encoding='utf-8').write('\n'.join(full))
        if not POST:                             # 다시 읽은 글은 따로 둔다 — 엮어 둔 글(keep)을 덮지 않는다
            io.open(os.path.join(OUT, 'park_reread.json'), 'w', encoding='utf-8').write(json.dumps(PRE, ensure_ascii=False))
            kept = json.load(io.open(PRE_F, encoding='utf-8'))
            diff = sorted(int(k) for k in PRE if PRE[k] != kept.get(k))
            print('다시 읽은 글이 엮어 둔 글과 다른 사례 %d개: %s' % (len(diff), diff))
    if write:
        base = os.path.join(CASE, 'data', '민사법')
        # 사례집 목차로 풀기의 본문(문제 + 답안)
        fp = os.path.join(base, 'casebook_cases.json')
        raw = io.open(fp, encoding='utf-8', newline='').read()
        cb = json.loads(raw)
        n = 0
        for uid, v in cb.items():
            eid = (v.get('source') or {}).get('examId') or ''
            m = re.fullmatch(r'민사법_박승수_(\d{3})_사례', eid)
            if m and int(m.group(1)) in answers:
                no = int(m.group(1))
                dd = json.load(io.open(os.path.join(DATA, eid + '.json'), encoding='utf-8'))
                v['text'] = dd['problemText'] + '\n\n' + answers[no][0]
                n += 1
        safe_write(fp, dump_like(raw, cb))
        print('casebook_cases.json 본문 %d건 갱신' % n)
        # 목록(index.json)의 사실관계 요약·설문 수를 손 교정(PROB·QADD)된 사례 파일에 맞춘다 — 달라진 칸만
        fp = os.path.join(base, 'index.json')
        raw = io.open(fp, encoding='utf-8', newline='').read()
        idx = json.loads(raw)
        n = 0
        for e in idx['exams']:
            m = re.fullmatch(r'민사법_박승수_(\d{3})_사례', e['id'])
            if not (m and int(m.group(1)) in answers):
                continue
            dd = json.load(io.open(os.path.join(DATA, e['id'] + '.json'), encoding='utf-8'))
            fs = PIPE.fact_summary(dd.get('problemText') or '')
            ch = False
            if fs and e.get('factSummary') != fs:
                e['factSummary'] = fs
                ch = True
            qs = dd.get('questions') or []
            if qs and len(qs) != len(e.get('questions') or []):
                e['questions'] = qs
                e['groups'] = [{'key': '문%d' % q['no'], 'label': '문%d' % q['no'], 'count': 1, 'points': q.get('points') or 0} for q in qs]
                e['totalPoints'] = sum(q.get('points') or 0 for q in qs)
                ch = True
            n += ch
        if n:
            safe_write(fp, dump_like(raw, idx))
        print('index.json 요약·설문 %d건 갱신' % n)
        if fixed:
            fp = os.path.join(base, 'index.json')
            raw = io.open(fp, encoding='utf-8', newline='').read()
            idx = json.loads(raw)
            for e in idx['exams']:
                m = re.fullmatch(r'민사법_박승수_(\d{3})_사례', e['id'])
                if m and int(m.group(1)) in fixed:
                    qs, guessed, iids, prob = fixed[int(m.group(1))]
                    e['issueIds'] = iids
                    e['factSummary'] = PIPE.fact_summary(prob)
                    e['questions'] = qs
                    e['groups'] = [{'key': '문%d' % q['no'], 'label': '문%d' % q['no'], 'count': 1, 'points': q['points'] or 0} for q in qs]
                    e['totalPoints'] = sum(q['points'] or 0 for q in qs)
                    e['pointsGuessed'] = guessed
            by_issue = idx.get('byIssue') or {}
            touched = set()
            for no2, (qs, guessed, iids, prob) in fixed.items():
                eid2 = '민사법_박승수_%03d_사례' % no2
                for i, v in by_issue.items():
                    if eid2 in v:
                        v.remove(eid2)
                        touched.add(i)
                for i in iids:
                    by_issue.setdefault(i, []).append(eid2)
                    touched.add(i)
            for it in idx.get('issues') or []:
                if it['id'] in touched:
                    it['examCount'] = len(by_issue.get(it['id']) or [])
            safe_write(fp, dump_like(raw, idx))
            fp = os.path.join(base, 'casebook_toc.json')
            raw = io.open(fp, encoding='utf-8', newline='').read()
            toc = json.loads(raw)
            for part in toc.get(PIPE.BOOK_KEY, {}).get('parts', []):
                for c2 in part['cases']:
                    if c2.get('caseNo') in fixed:
                        title = c2['label'].split(' — ')[0]
                        c2['label'] = title + ' — ' + PIPE.fact_summary(fixed[c2['caseNo']][3])[:60]
            safe_write(fp, dump_like(raw, toc))
            print('문제를 다시 세운 사례', sorted(fixed), '— 색인·목차 갱신')
        json.dump(TAGS, io.open(os.path.join(OUT, 'park_tags.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    json.dump(CITE_MISS, io.open(os.path.join(OUT, 'park_cite_miss.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('사례 %d개' % len(full))
    for k, v in LOG.most_common():
        print('  %s: %d' % (k, v))
    for k, v in J.LOG.most_common():
        print('  %s: %d' % (k, v))
    print('닮은 글자 교정', sum(conf_log.values()), '곳 ·', len(conf_log), '종')
    print('   ' + ' | '.join('%s→%s×%d' % (k[0], k[1], n) for k, n in sorted(conf_log.items(), key=lambda kv: -kv[1])[:60]))
    cover.sort()
    if cover:
        vals = [r[0] for r in cover]
        print('덮임(옛 낱말이 새 답안에 남은 비율): 가운데 %.0f%% · 낮은 열 %s' % (100 * vals[len(vals) // 2], [(r[1], '%.0f%%' % (100 * r[0]), r[2], r[3]) for r in cover[:10]]))
    print('경고 %d건' % len(WARN))
    for w in WARN:
        print('  ⚠', w)
    for w in clog[:20]:
        print('  ', w)
    print('사이트 데이터와 답안이 다른 사례 %d개%s' % (len(changed), ': %s' % changed if changed else ''))
    print('썼다' if write else '(보고만)')
    if '--check' in sys.argv and (changed or WARN):
        sys.exit(1)


if __name__ == '__main__':
    main()
