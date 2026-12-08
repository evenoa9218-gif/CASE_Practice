import json,sys,collections,re
b=sys.argv[1]; Dd=f'/tmp/bk/{b}'
items=json.load(open(f'{Dd}/items.json')); pos=json.load(open(f'{Dd}/pos.json')); segs=json.load(open(f'{Dd}/segs.json'))
T=json.load(open(f'{Dd}/tmpdata.json'))
P={(k,q):s for k,q,s in pos}
C='①②③④⑤⑥⑦⑧⑨⑩'
WIN={'mc':(-.45,.4),'pa':(-.45,.4),'c':(-.85,-.15),'b':(-.65,-.25),'a':(-.75,-.15),'mb':(-.6,.3)}[b]
byg=collections.defaultdict(list)
for i,it in enumerate(items):
    it['sid']=P[(it['key'],it['ms'])]
    if 'g' not in it: continue
    t=T[it['key']]['text']; pre=t[:it['ms']].rstrip()
    if pre and pre[-1] in C: continue          # word right after an existing mark
    g=it['g']
    if not it.get('atprev') and not (WIN[0]*it['lh']<g['off']<WIN[1]*it['lh']): continue
    byg[(it['p'],g['x'],g['y'])].append(i)
best={}
for gk,ii in byg.items():
    i=min(ii,key=lambda i:abs(items[i]['g']['off'])); best[i]=gk
L={'k':{},'i':{},'x':[]}; bad=[]; stat=collections.Counter()
for sid,s in enumerate(segs):
    ii=sorted([i for i in best if items[i]['sid']==sid],key=lambda i:items[i]['ms'])
    need=s['n2']-s['n1']-1
    if len(ii)==need:
        for n,i in enumerate(ii): L['i'][str(i)]=C[s['n1']+n]
        stat['ok']+=1
    else: bad.append((sid,len(ii),need,ii)); stat['mismatch']+=1
json.dump(L,open(f'{Dd}/labels2.json','w'),ensure_ascii=False); json.dump(bad,open(f'{Dd}/bad.json','w'))
json.dump(items,open(f'{Dd}/items.json','w'),ensure_ascii=False)
print(b,dict(stat),'assigned',len(L['i']))
for sid,n,need,ii in bad: print('  ',sid,n,'/',need,segs[sid]['key'],segs[sid]['ctx'][:90].replace('\n','⏎'))
