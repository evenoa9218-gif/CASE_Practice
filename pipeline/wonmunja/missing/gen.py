import json,re,sys
C='①②③④⑤⑥⑦⑧⑨⑩'
CFG={'mb':'민사법','mc':'민사법','a':'형사법','b':'형사법','c':'형사법','pa':'공법'}
b=sys.argv[1]; D=json.load(open(f'/home/user/CASE_Practice/data/{CFG[b]}/casebook_cases.json'))
G=re.compile(r'(?:\([의피파기하]|[2-9]|[㉠-㉻@©®])(?=\s)')
segs=[]; out={}; pos=[]
for k,v in D.items():
    if re.match(r'[a-z]+',k).group()!=b: continue
    t=v['text']; ins=[]; base=0
    for para in t.split('\n'):
        ms=[(m.start(),C.index(m.group())+1) for m in re.finditer('['+C+']',para)]
        for (p1,n1),(p2,n2) in zip(ms,ms[1:]):
            if p2-p1>160 or p2-p1<4 or n2<=n1+1: continue
            sid=len(segs); segs.append(dict(key=k,n1=n1,n2=n2,ctx=para[max(0,p1-10):p2+12]))
            for q in range(base+p1+1,base+p2):
                if t[q-1].isspace() and not t[q].isspace():
                    ins.append((q,'⊗' if G.match(t,q) else '⊕ ',sid))
        base+=len(para)+1
    for q,s,sid in sorted(ins,reverse=True): t=t[:q]+s+t[q:]
    sh=0
    for q,s,sid in sorted(ins): pos.append((k,q+sh,sid)); sh+=len(s)
    if ins: out[k]=t
for k,t in out.items(): D[k]['text']=t
json.dump(D,open(f'/tmp/bk/{b}/tmpdata.json','w'),ensure_ascii=False)
json.dump(segs,open(f'/tmp/bk/{b}/segs.json','w'),ensure_ascii=False)
print(b,len(segs),'segs', sum(t.count('⊕')+t.count('⊗') for t in out.values()),'cands')
json.dump(pos,open(f'/tmp/bk/{b}/pos.json','w'))
