import os
HERE=os.path.dirname(os.path.abspath(__file__))
W=os.environ.get('INSIGHT_WORK','/tmp/insight_work'); os.makedirs(W,exist_ok=True)
import sys,re,os
exec(open(HERE+'/fixes.py',encoding='utf-8').read())
os.makedirs(W+'/out',exist_ok=True)
bad=0
for k in range(15):
    t=open(HERE+f'/keep/draft_{k:02d}.txt').read()
    for j in JOIN:
        t=t.replace(j,j.replace('␣',''))
    t=t.replace('␣',' ')
    t=re.sub(r'(\d{4}\.(?: ?\d{1,2}\.)?)\n(\d{1,2}\.)',r'\1 \2',t)
    t=re.sub(r"\n⟦\|문제(\d)\.⟧","",t)
    t=re.sub(r"⟦문제(\d)\.\|⟧ ?",r"문제 \1. ",t)
    t=re.sub(r"⟦문제(\d)\.[己江內成]\|([乙丙丁戊])⟧",r"문제 \1. \2",t)
    t=re.sub(r" ?⟦사'\|새⟧","사'",t)
    t=t.replace("⟦人K|사(⟧","사(").replace("⟦人｝|사⟧","사")
    drop=re.findall(r"⟦\|([가-힣,·()0-9]+)⟧",t)
    for d in drop:
        if re.fullmatch(r"\d*[가-힣,·]+(\(\d\))?",d) and len(d)>=4: t=t.replace(f"⟦|{d}⟧","",1); print('   drop',k,d,file=sys.stderr)
    t=re.sub(r"⟦\|\)[^⟧]*?\(\d⟧\)",")",t)
    t=re.sub(r"([가-힣]) \((제\d|대판)",r"\1(\2",t)
    t=t.replace("©","ⓒ").replace("®","ⓑ").replace("@","ⓐ")
    t=re.sub(r"\((\d) \)",r"(\1)",t); t=t.replace(" ·","·")
    t=re.sub(r"(\d{4})\. ?(\d{1,2})\. ?(\d{1,2})\.",r"\1. \2. \3.",t); t=re.sub(r"(\d{4})\.(\d{1,2})\.",r"\1. \2.",t)
    for old,new in FIX.get(k,[]):
        if t.count(old)!=1: print(f'!! case {k}: {t.count(old)}x {old!r}'); bad+=1; continue
        t=t.replace(old,new)
    open(W+f'/out/case_{k:02d}.txt','w').write(t)
    if len(sys.argv)>1 and int(sys.argv[1])==k: print(t)
    left=re.findall(r'⟦[^⟧]*⟧',t)
    print(f'-- case {k}: 남은 표시 {len(left)}',file=sys.stderr)
    for m in re.finditer(r'⟦[^⟧]*⟧',t): print('     ',repr(t[max(0,m.start()-30):m.end()+22]),file=sys.stderr)
print('bad',bad,file=sys.stderr)
