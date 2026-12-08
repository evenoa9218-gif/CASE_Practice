# page-sequence matching for books without a usable text layer
import os,sys,json,re,collections,difflib,bisect,glob,statistics
sys.path.insert(0,'/tmp/work')
from wm import *
from dm import circ,K2,SUS
import cv2,numpy as np
def pages():
    s=open(f'/tmp/bk/{BK}_re.txt',encoding='utf-8-sig').read()
    pgs=re.split(r'<<<PAGE p(\d+)>>>\n?',s)
    return {int(pgs[i])+1:pgs[i+1] for i in range(1,len(pgs),2)}
def lines_of(im):
    """text lines: list of (y0,y1,x0,x1)"""
    bw=(im<200); rows=bw[:, :].sum(1)
    out=[];y=0;H=len(rows)
    while y<H:
        if rows[y]>2:
            y0=y
            while y<H and rows[y]>2: y+=1
            if y-y0>=10:
                cols=np.nonzero(bw[y0:y].sum(0)>0)[0]
                out.append((y0,y,int(cols[0]),int(cols[-1])))
        else: y+=1
    return out
def pglyphs(p):
    im=cv2.imread(pg(p),0)
    if im is None: return [],[]
    im=im[:, :int(im.shape[1]*0.93)]   # drop thumb tab at right edge
    ls=lines_of(im); res=[]
    tot=sum(l[3]-l[2] for l in ls) or 1; acc=0
    for (y0,y1,x0,x1) in ls:
        Y0=max(0,y0-6); Y1=min(im.shape[0],y1+6)
        cs=circ((im[Y0:Y1]<TH).astype(np.uint8),None,0,Y0,minbins=30)
        for (x,y,w,h) in sorted(cs):
            if y+h/2<y0-2 or y+h/2>y1+2: continue
            crop=im[max(0,y-3):y+h+3,max(0,x-3):x+w+3]
            res.append(dict(p=p,x=x,y=y,w=w,h=h,f=(acc+max(0,x-x0))/tot,img=cv2.resize(crop,(32,32),interpolation=cv2.INTER_AREA).flatten().tolist()))
        acc+=x1-x0
    # dedupe (same glyph found from two overlapping line windows)
    out=[]
    for g in res:
        if not any(abs(g['x']-o['x'])<5 and abs(g['y']-o['y'])<5 for o in out): out.append(g)
    return out,ls
def build():
    P=pages(); D=json.load(open(DPATH)); ks=keys(D)
    tl=[];tp=[]
    pstart={}
    for p in sorted(P):
        pstart[p]=len(tl)
        for ch in P[p]:
            if K2.match(ch): tl.append(ch); tp.append(p)
    tl=''.join(tl); plen=collections.Counter(tp)
    rx=re.compile(SUS); R=lambda a,b: difflib.SequenceMatcher(None,a,b).ratio()
    items=[]
    for k in ks:
        t=D[k]['text']; nt=[];nm=[]
        for i,ch in enumerate(t):
            if K2.match(ch): nt.append(ch); nm.append(i)
        nt=''.join(nt); anc=[]
        for o in range(0,len(nt)-16,24):
            f=tl.find(nt[o:o+16])
            if f>=0 and tl.find(nt[o:o+16],f+1)<0: anc.append((o,f))
        if len(anc)>4:
            dd=[f-o for o,f in anc]; good=[]
            for n,(o,f) in enumerate(anc):
                med=statistics.median(dd[max(0,n-3):n+4])
                if abs((f-o)-med)<1500: good.append((o,f))
            anc=good
        ao=[a[0] for a in anc]
        for m in rx.finditer(t):
            e=m.end(); j=bisect.bisect_left(nm,e); N=nt[j:j+14]; Pp=nt[max(0,j-10):j]
            it=dict(key=k,ms=m.start(),me=e,mark=m.group(),N=N,ctx=(t[max(0,m.start()-10):m.start()]+'【'+m.group()+'】'+t[e:e+14]).replace('\n','⏎'))
            items.append(it)
            if not anc: continue
            n=bisect.bisect_left(ao,j); lo_a=anc[n-1] if n>0 else None; hi_a=anc[n] if n<len(anc) else None
            lo=(lo_a[1] if lo_a else hi_a[1]-(hi_a[0]-j)-600); hi=(hi_a[1]+16 if hi_a else lo_a[1]+(j-lo_a[0])+600); lo=max(0,lo-30)
            q=-1
            for L in (14,10,7,5):
                nn=N[:L]
                if len(nn)<5: continue
                c=[x.start()+lo for x in re.finditer(re.escape(nn),tl[lo:hi])]
                if c:
                    q=max(c,key=lambda x:R(tl[max(0,x-10):x],Pp)); it['conf']=round(R(tl[max(0,q-10):q],Pp),2) if len(c)>1 else 1.0; break
            if q<0:
                # interpolate from anchors
                a=lo_a or hi_a; q=a[1]+(j-a[0]); it['conf']=0.3
                if not (0<=q<len(tl)): continue
            p=tp[min(q,len(tp)-1)]; it['p']=p; it['f']=(q-pstart[p])/max(1,plen[p]); it['q']=q
    bypage=collections.defaultdict(list)
    for i,it in enumerate(items):
        if 'p' in it: bypage[it['p']].append(i)
    G=[]; stat=collections.Counter()
    for p in sorted(bypage):
        gl,ls=pglyphs(p); ms=sorted(bypage[p],key=lambda i:items[i]['q'])
        base=len(G); G.extend(gl)
        if len(gl)==len(ms):
            for a,i in enumerate(ms): items[i]['gi']=base+a; items[i]['how']='eq'
            stat['eq pages']+=1; stat['eq marks']+=len(ms)
        else:
            # monotone DP alignment on fractional position
            n,m=len(ms),len(gl); INF=1e9; gap=0.06
            dp=[[INF]*(m+1) for _ in range(n+1)]; bk={}
            dp[0][0]=0
            for a in range(n+1):
                for b in range(m+1):
                    if dp[a][b]>=INF: continue
                    if a<n and b<m:
                        c=dp[a][b]+abs(items[ms[a]]['f']-gl[b]['f'])
                        if c<dp[a+1][b+1]: dp[a+1][b+1]=c; bk[(a+1,b+1)]=(a,b)
                    if a<n and dp[a][b]+gap<dp[a+1][b]: dp[a+1][b]=dp[a][b]+gap; bk[(a+1,b)]=(a,b)
                    if b<m and dp[a][b]+gap<dp[a][b+1]: dp[a][b+1]=dp[a][b]+gap; bk[(a,b+1)]=(a,b)
            a,b=n,m
            while (a,b)!=(0,0):
                pa_,pb_=bk[(a,b)]
                if pa_==a-1 and pb_==b-1: items[ms[a-1]]['gi']=base+b-1; items[ms[a-1]]['how']='dp'
                a,b=pa_,pb_
            stat['ne pages']+=1; stat['ne marks']+=len(ms); stat['ne glyphs']+=len(gl)
    json.dump(items,open(f'{DIR}/items.json','w'),ensure_ascii=False); json.dump(G,open(f'{DIR}/pglyphs.json','w'))
    print(len(items),'items; on page',sum('p' in i for i in items),'with glyph',sum('gi' in i for i in items),dict(stat))
def attach():
    """copy glyph into items as dm-format so dm cluster/mont/apply work; add xe/yc/lh for strips"""
    items=json.load(open(f'{DIR}/items.json')); G=json.load(open(f'{DIR}/pglyphs.json'))
    for it in items:
        it.pop('g',None)
        if 'gi' in it:
            g=G[it['gi']]; it['g']=dict(x=g['x'],y=g['y'],w=g['w'],h=g['h'],img=g['img'])
            it['wi']=0; it['xe']=g['x']+g['w']+4; it['yc']=g['y']+g['h']/2; it['lh']=g['h']
    json.dump(items,open(f'{DIR}/items.json','w'),ensure_ascii=False)
if __name__=='__main__':
    build(); attach()
