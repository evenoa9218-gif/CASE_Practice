# 박승수 책 — 제목 줄 옆의 작은 글씨(배점 「(2점)」· 두문자 딱지 · 곁말 「— 재항변」) 57곳. OCR 이 못 읽어 떼어 두던 것을
# 쪽 그림(tools\park_tagview.py → out\view\parktags_N.png)을 보고 적었다. 차례는 out\park_tags.json(처음 뽑은 판 = park_tags_v1.json) 그대로.
#   두문자 딱지는 책에서 칸 테두리 글씨 — 「[이지귀위]」로 적는다. 붙일 때 앞에 빈칸을 둔다(본문 속 괄호 24번만 붙여 쓴다).
import io, json, os
READ = ['(5점)', '[권대법정남]', '(2점)', '(1점)', '— 재항변', '— 매매계약체결 함', '(+1점)', '[이지귀위]', '(2점)', '(2점)',
        '[이불귀위]', '[적정균형실외]', '— 본안요건', '(2점)', '(5점)', '(2점)', '(2점)', '(2점)', '(2점)', '(2점)',
        '[동적상금]', '(2점)', '(6점)', '(5점)', '^(甲의 물건인도채무)', '— 경합', '(2점)', '(2점)', '— 분할채무', '(7점)',
        '(2점)', '(2점)', '(5점)', '(5점)', '(2점)', '(청구취지 :', '— C의 항변', '(7점)', '(2점)', '(2점)',
        '(3점)', '(7점)', '(2점)', '(2점)', '(+1점)', '(+1점)', '(2점)', '(5점)', '— 본안요건', '(2점)',
        '(2점)', '(6점)', '[성진참침제]', '(+1점)', '[권율액반범방기]', '[권율액반범방기]', '(2점)']
_here = os.path.dirname(os.path.abspath(__file__))
_f = next((f for f in (os.path.join(_here, 'keep', 'park_tags_v1.json'), os.path.join(r'C:\Users\82109\_civil\out', 'park_tags_v1.json')) if os.path.exists(f)), None)
_tags = json.load(io.open(_f, encoding='utf-8'))
assert len(_tags) == len(READ) == 57, (len(_tags), len(READ))
TAG_TEXT = {}
for t, s in zip(_tags, READ):
    key = '%d:%d' % (t['p'], t['box'][1] // 10 * 10 + t['box'][0] // 100)
    assert key not in TAG_TEXT, key
    TAG_TEXT[key] = s[1:] if s.startswith('^') else ' ' + s
