"""남은 원문자 오독(2026-12-10) 확정표 fix_rest.json 을 casebook_cases.json 에 반영한다.
marks: [키, 교정 전 위치, 옛 글자, 새 글자] — 위치의 글자가 옛 글자와 같을 때만 바꾼다.
words: [키, 옛 글, 새 글] — 그 사례 글에 꼭 한 번 나올 때만 바꾼다(marks 다음에 적용).
사용: python pipeline/wonmunja/rest/apply_rest.py [--write]"""
import json,sys,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
FN=next((a for a in sys.argv[1:] if a.endswith('.json')),'fix_rest.json')
F=json.load(open(Path(__file__).with_name(FN),encoding='utf-8'))
SUB={'m':'민사법','a':'형사법','b':'형사법','c':'형사법','p':'공법'}
data={}; n=collections.Counter()
def D(k):
    s=SUB[k[0]]
    if s not in data: data[s]=json.load(open(ROOT/f'data/{s}/casebook_cases.json',encoding='utf-8'))
    return data[s]
by=collections.defaultdict(list)
for k,pos,old,new in F['marks']: by[k].append((pos,old,new))
for k,es in by.items():
    t=D(k)[k]['text']
    for pos,old,new in sorted(es,reverse=True):
        if t[pos:pos+len(old)]!=old: sys.exit(f'{k}@{pos}: {t[pos:pos+len(old)]!r} != {old!r}')
        t=t[:pos]+new+t[pos+len(old):]; n['marks']+=1
    D(k)[k]['text']=t
for k,old,new in F['words']:
    t=D(k)[k]['text']
    if t.count(old)!=1: sys.exit(f'{k}: {old!r} x{t.count(old)}')
    D(k)[k]['text']=t.replace(old,new); n['words']+=1
print(dict(n))
if '--write' in sys.argv:
    for s,d in data.items(): open(ROOT/f'data/{s}/casebook_cases.json','w',encoding='utf-8').write(json.dumps(d,ensure_ascii=False))
    print('written')
