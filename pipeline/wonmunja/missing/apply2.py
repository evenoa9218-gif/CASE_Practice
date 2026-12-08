import json,sys,re,collections
b=sys.argv[1]; W=len(sys.argv)>2; Dd=f'/tmp/bk/{b}'
CFG={'mb':'민사법','mc':'민사법','a':'형사법','b':'형사법','c':'형사법','pa':'공법'}
P=f'/home/user/CASE_Practice/data/{CFG[b]}/casebook_cases.json'
items=json.load(open(f'{Dd}/items.json')); T=json.load(open(f'{Dd}/tmpdata.json')); R=json.load(open(P))
L={}
for f in ['labels2_ok.json','labels2_manual.json']:
    try: d=json.load(open(f'{Dd}/{f}'))
    except FileNotFoundError: continue
    L.update(d.get('i',{}))
X=json.load(open(f'{Dd}/labels2_manual.json')).get('x',[]) if __import__('os').path.exists(f'{Dd}/labels2_manual.json') else []
ed=collections.defaultdict(list); c=collections.Counter()
for i,lab in L.items():
    it=items[int(i)]
    if not lab: continue
    ms=it['ms']; t0=T[it['key']]['text']; m=re.search(r'⊗(\S{1,2}) $',t0[:ms])
    if it['mark']=='⊕' and m: ms=m.start(); c['(garbage merged)']+=1
    ed[it['key']].append((ms,it['me'],lab)); c[(it['mark'],lab)]+=1
keys={k for k in T if re.match(r'[a-z]+',k).group()==b}
n=0
for k in keys:
    t=T[k]['text']
    for s0,e0,new in sorted(ed.get(k,[]),reverse=True): t=t[:s0]+new+t[e0:]
    t=t.replace('⊕ ','').replace('⊗','')
    assert '⊕' not in t,k
    if t!=R[k]['text']: n+=1
    R[k]['text']=t
for k,a,bb in X:
    t=R[k]['text']; assert t.count(a)==1,(k,a); R[k]['text']=t.replace(a,bb); c[('x',a,bb)]+=1
print(b,sum(c.values()),'edits in',n,'keys'); [print(' ',v,k) for k,v in c.most_common(8)]
if W: open(P,'w',encoding='utf-8').write(json.dumps(R,ensure_ascii=False)); print('written')
