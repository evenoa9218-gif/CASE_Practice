import os
HERE=os.path.dirname(os.path.abspath(__file__))
W=os.environ.get('INSIGHT_WORK','/tmp/insight_work'); os.makedirs(W,exist_ok=True)
import re,sys,json
exec(open(HERE+'/fixes.py',encoding='utf-8').read())
META=[(1,[13],291,"89","주주총회결의의 하자(2)"),(1,[14],434,"128","표현대표이사, 부실등기의 효력(1)"),(1,[15],552,"158","업무집행관여자의 책임"),
(2,[14],143,"47","타인명의에 의한 주식인수 시 주주의 확정(1)"),(2,[16],250,"78","의결권의 대리행사(1)"),(6,[16],87,"26","매수인의 목적물 검사 및 하자 통지 의무(1)"),
(7,[15],505,"144","자기거래(5)"),(7,[17],59,"15","상호를 속용하는 영업양수인의 책임(4)"),(8,[17,18],282,"87","주주제안권, 결의반대주주의 주식매수청구권"),
(9,[22],550,"157","이사의 제3자에 대한 책임(4)"),(10,[17,18],299,"91","주주총회결의의 하자(4)"),(10,[20],744,"210","소수주주의 주식매수청구권(3)"),
(11,[15,16],592,"168","대표소송(9)"),(13,[17],77,"23","상사법정이율"),(15,[16],398,"117","전단적 대표행위(1)")]
out=[];bad=0
for k,(rnd,qs,p0,no,title) in enumerate(META):
    t=open(W+f'/out/case_{k:02d}.txt').read()
    assert t.count(START[k])==1,(k,t.count(START[k]))
    t=t[t.index(START[k]):]
    t=re.sub(r"\n?<<p\d+>>\n","\n",t)
    t="\n".join(l.rstrip() for l in t.split("\n")).strip()
    t=re.sub(r"\n{2,}","\n",t)
    if '⟦' in t or '␣' in t: bad+=1; print('!! 표시 남음',k,re.findall(r'.{10}⟦[^⟧]*⟧.{5}',t))
    for l in t.split("\n"):
        cs=re.findall(r"[ⓐ-ⓩ]",l)
        if cs and cs!=[chr(0x24d0+i) for i in range(len(cs))]: print(f'  원문자 순서 {k}:',''.join(cs),l[:60])
    out.append({"round":rnd,"qs":qs,"bookPdfPage":p0,"caseNo":no,"title":title,"text":t})
# 저장소 자료 꼴로: 배점은 시험 파일(시험지 배점)에서만 가져온다
ROOT=os.path.dirname(os.path.dirname(HERE))
res=[]
for c in out:
    eid=f"민사법_변시_{c['round']}회_사례"
    ex=json.load(open(f"{ROOT}/data/민사법/exams/{eid}.json",encoding='utf-8'))
    hit=[(g['key'],q) for g in ex['groups'] for q in g['questions'] if str(q['no']) in [str(n) for n in c['qs']]]
    assert len(hit)==len(c['qs']) and len({k for k,_ in hit})==1,(eid,c['qs'])
    res.append({"caseNo":c['caseNo'],"title":c['title'],"round":c['round'],"examId":eid,"groupKey":hit[0][0],
        "questionNos":[str(n) for n in c['qs']],"points":[q['points'] for _,q in hit],"bookPage":c['bookPdfPage']-16,"text":c['text']})
dst=f"{ROOT}/pipeline/casebook/commercial_insight_bar.json"
if '--write' in sys.argv:
    json.dump(res,open(dst,'w',encoding='utf-8'),ensure_ascii=False,indent=1); print('썼다',dst)
else:
    cur=json.load(open(dst,encoding='utf-8')) if os.path.exists(dst) else None
    print('저장소 자료와', '같다' if cur==res else '다르다', '(--write 로 쓴다)')
print('bad',bad,[len(c['text']) for c in res])
