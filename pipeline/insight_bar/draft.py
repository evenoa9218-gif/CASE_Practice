import os
HERE=os.path.dirname(os.path.abspath(__file__))
W=os.environ.get('INSIGHT_WORK','/tmp/insight_work'); os.makedirs(W,exist_ok=True)
import sys,re,json,difflib,pymupdf
from collections import Counter
PDF=sys.argv[1]
doc=pymupdf.open(PDF)
R=json.load(open(W+'/ins_bar.json'))
CASES=[(1,[13],291,295),(1,[14],434,438),(1,[15],552,555),(2,[14],143,146),(2,[16],250,255),
(6,[16],87,90),(7,[15],505,509),(7,[17],59,61),(8,[17,18],282,287),(9,[22],550,552),
(10,[17,18],299,307),(10,[20],744,746),(11,[15,16],592,598),(13,[17],77,80),(15,[16],398,400)]
TR=str.maketrans({'（':'(','）':')','•':'·','‘':"'",'’':"'",'“':'"','”':'"','［':'[','］':']','＜':'(','｛':'(','：':':','；':';','＞':'>'})
# 말뭉치: 책 전체 낱말(줄 안쪽 것만)
tok=Counter();big=Counter()
PN=str.maketrans({c:'○' for c in '甲乙丙丁戊江己內成'})
PIECE=re.compile(r"[가-힣A-Za-z0-9○]+")
for pg in doc:
    for l in pg.get_text().translate(TR).translate(PN).split('\n'):
        ws=l.split()
        if len(ws)<3: continue
        ws=ws[1:-1]
        for w in ws: tok.update(PIECE.findall(w))
        for a,b in zip(ws,ws[1:]):
            pa=PIECE.findall(a); pb=PIECE.findall(b)
            if pa and pb and a.endswith(pa[-1]) and b.startswith(pb[0]): big[(pa[-1],pb[0])]+=1
def page_lines(p):
    ws=doc[p].get_text("words")
    rows={}
    for x0,y0,x1,y1,w,b,l,n in ws:
        rows.setdefault((b,l),[]).append((x0,y0,x1,y1,w))
    lines=[]
    for k,v in rows.items():
        v.sort()
        lines.append([min(a[0] for a in v),min(a[1] for a in v),max(a[2] for a in v),max(a[3] for a in v)," ".join(a[4] for a in v)])
    lines.sort(key=lambda a:(round(a[1]/4),a[0]))
    # 같은 줄 합치기
    out=[]
    for ln in lines:
        if out and abs(out[-1][1]-ln[1])<4 and ln[0]>=out[-1][2]-2:
            out[-1][2]=ln[2]; out[-1][4]+=" "+ln[4]; out[-1][3]=max(out[-1][3],ln[3])
        else: out.append(ln)
    return out
PARTY=set('甲乙丙丁戊'); CIRC=set('①②③④⑤⑥⑦⑧⑨⑩')
def decide(x,y):
    if '인사이트' in y or '해설편' in y: return x
    if x=='' and re.fullmatch(r'[\d|I;.]+',y): return x
    if x and set(x)&CIRC and not set(y)&CIRC: return x
    if x in ('2)','(2)','2','2항','2.') and re.fullmatch(r'\(?[기자]',y): return x
    if (x,y) in {('분','뿐'),('증','중'),('종','중')}: return y
    if len(x)<=2 and len(y)<=2 and set(y)&PARTY and not set(x)&PARTY: return y
    if re.fullmatch(r'[A-Z]',y) and not re.fullmatch(r'[A-Z]',x) and len(x)<=1: return y
    if re.fullmatch(r'[A-Z]',x) and re.fullmatch(r'[a-z]',y): return x
    if re.fullmatch(r'[가-힣]',x) and re.fullmatch(r'[가-힣]',y): return x
    if x in ("'",'"') and y=='': return x
    if x in ('@','®','©'): return {'@':'ⓐ','®':'ⓑ','©':'ⓒ'}[x]
    if x=='(' or (x=='' and y=='('): return '('
    return None
HEADL=re.compile(r"(변시\s*\d|모고\s*[(（])")
for k,(rnd,qs,p0,p1) in enumerate(CASES):
    L=[]  # (page,x0,x1,text,rm)
    for p in range(p0,p1+1):
        pl=[l for l in page_lines(p)]
        body=[l for i,l in enumerate(pl) if not (i<2 and re.search(r"인사이트상법|[|;I]\s*\d{2,4}\s*$|^\s*\d{2,4}\s*[|I]",l[4]))]
        heads=[i for i,l in enumerate(body) if HEADL.search(l[4]) and i<4]
        if p==p0:
            s=[i for i in heads if re.search(rf"변시\s*{rnd}\D",body[i][4])]; assert s,(rnd,p)
            body=body[s[0]+1:]; heads=[i-s[0]-1 for i in heads if i>s[0]]
        if p==p1:
            if heads: body=body[:heads[0]]
            else: body=[]
        if not body: continue
        rm=max(l[2] for l in body)
        for l in body: L.append((p,l[0],l[2],l[4].translate(TR),rm))
    full="\n".join(l[3] for l in L)+"\n"
    r=[x for x in R if x['round']==rnd and abs(x['page']-p0)<=1][0]
    b=re.sub(r"\s+","",re.sub(r"<<<PAGE p\d+>>>","",r['text']).translate(TR))
    idx=[i for i,ch in enumerate(full) if not ch.isspace()]
    a="".join(full[i] for i in idx)
    ops=[o for o in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes() if o[0]!='equal']
    out=list(full)
    for tag,i1,i2,j1,j2 in reversed(ops):
        x,y=a[i1:i2],b[j1:j2]
        d=decide(x,y)
        if d is None: d=f"⟦{x}|{y}⟧"
        if i1==i2:
            pos=idx[i1] if i1<len(idx) else len(full)
            if d: out.insert(pos,d)
        else:
            s,e=idx[i1],idx[i2-1]+1
            if '\n' in full[s:e]: continue
            out[s:e]=[d]
    lines="".join(out).split("\n")[:len(L)]
    # 줄 잇기
    txt="";
    for i,(meta,t) in enumerate(zip(L,lines)):
        p,x0,x1,_,rm=meta
        if i==0 or L[i-1][0]!=p: txt+=("\n" if txt and not txt.endswith("\n") else "")+f"<<p{p}>>\n"
        txt+=t
        nxt=lines[i+1] if i+1<len(lines) else ""
        nmeta=L[i+1] if i+1<len(L) else None
        if nmeta is None or nmeta[1] is None and False: txt+="\n"; continue
        short = x1 < rm-14
        lm=min(l[1] for l in L if l[0]==p and l[1] is not None)
        indent = nmeta[1] is not None and nmeta[0]==p and nmeta[1] > x0+6 and x0 < lm+8
        newitem = bool(re.match(r"\s*(\(?\d{1,2}[.)]|[①-⑩]|[A-Z]\.|문제|해설|〈|[가-하]\.)",nxt))
        if short or newitem or indent: txt+="\n"; continue
        A=t.split()[-1] if t.split() else ""; B=nxt.split()[0] if nxt.split() else ""
        pa=PIECE.findall(A.translate(PN)); pb=PIECE.findall(B.translate(PN))
        ok = pa and pb and A.translate(PN).endswith(pa[-1]) and B.translate(PN).startswith(pb[0])
        if ok and tok[pa[-1]+pb[0]]>=1 and tok[pa[-1]+pb[0]]>=big[(pa[-1],pb[0])]: txt+=""
        else: txt+="␣"
    open(W+f'/draft_{k:02d}.txt','w').write(txt)
    print(k,rnd,qs,len(txt),txt.count('⟦'))

import pickle
pickle.dump((tok,big),open(W+'/stats.pkl','wb'))
