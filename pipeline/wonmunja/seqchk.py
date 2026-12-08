import json,re,collections,sys
C='①②③④⑤⑥⑦⑧⑨⑩'
for sub,pres in [('민사법',['ma','mb','mc']),('형사법',['a','b','c']),('공법',['pa'])]:
    D=json.load(open(f'/home/user/CASE_Practice/data/{sub}/casebook_cases.json'))
    for pre in pres:
        cnt=collections.Counter(); ex=[]
        for k,v in D.items():
            if re.match(r'[a-z]+',k).group()!=pre: continue
            t=v['text']
            for para in t.split('\n'):
                ms=[(m.start(),C.index(m.group())+1) for m in re.finditer('['+C+']',para)]
                for (p1,n1),(p2,n2) in zip(ms,ms[1:]):
                    if p2-p1>160 or p2-p1<4: continue
                    seg=para[p1:p2]
                    if n2==n1+1: cnt['ok']+=1
                    elif n2==n1: cnt['same']+=1; ex.append((k,'same',para[max(0,p1-12):p2+14]))
                    elif n2>n1+1: cnt['skip']+=1; ex.append((k,'skip',para[max(0,p1-12):p2+14]))
                    else: cnt['back']+=1
        print(pre,dict(cnt))
        json.dump(ex,open(f'/tmp/work/seq_{pre}.json','w'),ensure_ascii=False)
