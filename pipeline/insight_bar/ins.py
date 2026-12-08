import os
HERE=os.path.dirname(os.path.abspath(__file__))
W=os.environ.get('INSIGHT_WORK','/tmp/insight_work'); os.makedirs(W,exist_ok=True)
import sys,re,json
t=open(sys.argv[1],encoding='utf-8-sig').read()
parts=re.split(r"^<<<PAGE p(\d+)>>>$",t,flags=re.M)
pages={int(parts[i]):parts[i+1] for i in range(1,len(parts)-1,2)}
last=max(pages)+1
body="";pos=[]
for i in range(20,last-20):
    pos.append((len(body),i)); body+=pages.get(i,"")+"\n"
HEAD=re.compile(r"(?:변시\s*(\d{1,2})\s*(?:회|호K|호\()?\s*[(（]?\s*(?:\d{4}|\d{3}\S)\s*[)）]?"
    r"|모고\s*[(（]\s*(\d{4})\s*[^\d\n]{0,4}\s*([1-3])\s*[)）])")
heads=[];prev=None
for m in HEAD.finditer(body):
    key=(m.group(1),m.group(2),m.group(3))
    if m.group(1) or key!=prev: heads.append(m)
    prev=key
def page_of(o):
    p=None
    for off,i in pos:
        if off<=o: p=i
        else: break
    return p
out=[]
for i,m in enumerate(heads):
    end=heads[i+1].start() if i+1<len(heads) else len(body)
    if m.group(1):
        pre=body[max(0,m.start()-120):m.start()]
        out.append({'round':int(m.group(1)),'page':page_of(m.start()),'pre':pre.split('\n')[-1].strip(),'text':body[m.end():end].strip(),'endpage':page_of(end)})
print(len(heads),len(out))
json.dump(out,open(W+'/ins_bar.json','w'),ensure_ascii=False,indent=1)
for c in out: print(c['round'],c['page'],c['endpage'],len(c['text']),'|',c['pre'][-50:])
