import cv2,numpy as np,glob,json,sys,os,re,collections,difflib,statistics,html
from multiprocessing import Pool
BK=os.environ['BK']; DIR=f'/tmp/bk/{BK}'
CFG={'mb':('민사법','mb'),'mc':('민사법','mc'),'me':('민사법','me'),'a':('형사법','a'),'b':('형사법','b'),'c':('형사법','c'),'pa':('공법','pa')}
SUB,PRE=CFG[BK]; DPATH=os.environ.get('DPATH') or f'/home/user/CASE_Practice/data/{SUB}/casebook_cases.json'
DPI=float(os.environ.get('DPI','150')); S=DPI/72
SMIN=int(os.environ.get('SMIN','15')); SMAX=int(os.environ.get('SMAX','30')); TH=int(os.environ.get('TH','205'))
KEEP=re.compile(r'[0-9A-Za-z가-힣一-龥]')
def norm(t): return ''.join(ch for ch in t if KEEP.match(ch))
def keys(D): return [k for k in D if re.match(r'[a-z]+',k).group()==PRE]
def pg(p): return f'{DIR}/pg/p-{p:04d}.pgm'
def words():
    f=f'{DIR}/words.json'
    if os.path.exists(f): return json.load(open(f))
    W=[];p=0
    for line in open(f'{DIR}/bbox.html',encoding='utf-8',errors='replace'):
        if '<page ' in line: p+=1
        m=re.search(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*)</word>',line)
        if m: W.append([p]+[float(m.group(i)) for i in range(1,5)]+[html.unescape(m.group(5))])
    json.dump(W,open(f,'w'),ensure_ascii=False); return W
def proc(f):
    pno=int(os.path.basename(f).split('-')[1].split('.')[0])
    g=cv2.imread(f,0)
    if g is None: return []
    bw=(g<TH).astype(np.uint8)
    n,lab,st,cen=cv2.connectedComponentsWithStats(bw,8)
    out=[]
    for i in range(1,n):
        x,y,w,h,a=st[i]
        if not(SMIN<=w<=SMAX and SMIN<=h<=SMAX): continue
        if abs(w-h)>4: continue
        m=(lab[y:y+h,x:x+w]==i)
        cy,cx=(h-1)/2,(w-1)/2; R=(w+h)/4
        yy,xx=np.nonzero(m); r=np.hypot(yy-cy,xx-cx); ang=np.arctan2(yy-cy,xx-cx)
        ring=r>0.78*R
        bins=np.unique(((ang[ring]+np.pi)/(2*np.pi)*36).astype(int)%36)
        if len(bins)<33: continue
        sub=bw[y:y+h,x:x+w]; Y,X=np.mgrid[0:h,0:w]; inner=np.hypot(Y-cy,X-cx)<0.62*R
        ink=int(sub[inner].sum())
        if ink<6: continue
        pad=3; crop=g[max(0,y-pad):y+h+pad,max(0,x-pad):x+w+pad]
        crop=cv2.resize(crop,(32,32),interpolation=cv2.INTER_AREA)
        out.append(dict(p=pno,x=int(x),y=int(y),w=int(w),h=int(h),ink=ink,img=crop.flatten().tolist()))
    return out
def detect():
    fs=sorted(glob.glob(f'{DIR}/pg/p-*.pgm'))
    with Pool(4) as P: res=P.map(proc,fs,chunksize=8)
    allg=[x for r in res for x in r]
    allg.sort(key=lambda d:(d['p'],d['y']//12,d['x']))
    json.dump(allg,open(f'{DIR}/glyphs.json','w'))
    print(len(allg), collections.Counter(d['w'] for d in allg).most_common(16))
def cluster(K):
    G=json.load(open(f'{DIR}/glyphs.json'))
    X=np.array([g['img'] for g in G],dtype=np.float32).reshape(-1,32,32)
    Y,Xg=np.mgrid[0:32,0:32]; inner=(np.hypot(Y-15.5,Xg-15.5)<10.2)
    F=np.array([(255-x)[inner] for x in X],dtype=np.float32)
    F=(F-F.mean(1,keepdims=True))/(F.std(1,keepdims=True)+1e-6)
    cv2.setRNGSeed(1)
    _,lab,cen=cv2.kmeans(F,K,None,(cv2.TERM_CRITERIA_EPS+cv2.TERM_CRITERIA_MAX_ITER,100,1e-4),8,cv2.KMEANS_PP_CENTERS)
    lab=lab.flatten()
    # distance to centre for ordering (outliers last)
    dist=np.linalg.norm(F-cen[lab],axis=1)
    for i,g in enumerate(G): g['k']=int(lab[i]); g['d']=float(dist[i])
    json.dump(G,open(f'{DIR}/glyphs.json','w'))
    order=sorted(range(K),key=lambda k:-np.sum(lab==k))
    PER=38; rows=[]
    for k in order:
        idx=np.nonzero(lab==k)[0]; idx=idx[np.argsort(dist[idx])]
        # show closest 19 and farthest 19
        show=list(idx[:PER//2])+list(idx[-(PER//2):]) if len(idx)>PER else list(idx)
        print(k,len(idx))
        row=np.full((40,70+PER*42),255,np.uint8)
        cv2.putText(row,str(k),(2,28),cv2.FONT_HERSHEY_SIMPLEX,0.7,0,2)
        for j,i in enumerate(show): row[:,70+j*42:70+j*42+40]=cv2.resize(X[i].astype(np.uint8),(40,40),interpolation=cv2.INTER_CUBIC)
        rows.append(row); rows.append(np.full((4,row.shape[1]),200,np.uint8))
    for n in range(0,len(rows),40): cv2.imwrite(f'{DIR}/clusters_{n//40}.png',np.vstack(rows[n:n+40]))
def mont(ks,path,per=30,size=44,all_=True):
    G=json.load(open(f'{DIR}/glyphs.json'))
    idx=[i for i,g in enumerate(G) if g.get('k') in ks]
    idx.sort(key=lambda i:(G[i]['k'],G[i]['d']))
    rows=[]
    for r in range(0,len(idx),per):
        row=np.full((size+14,per*(size+2)),255,np.uint8)
        for j,i in enumerate(idx[r:r+per]):
            c=cv2.resize(np.array(G[i]['img'],np.uint8).reshape(32,32),(size,size),interpolation=cv2.INTER_CUBIC)
            row[:size,j*(size+2):j*(size+2)+size]=c
            cv2.putText(row,str(i),(j*(size+2),size+11),cv2.FONT_HERSHEY_SIMPLEX,0.36,0,1)
        rows.append(row)
    for n in range(0,len(rows),22): cv2.imwrite(f'{path}_{n//22}.png',np.vstack(rows[n:n+22]))
    print(len(idx),'glyphs',(len(rows)+21)//22,'files')
def label():
    """labels.json: {"k": {"<cluster>": "①"|""}, "g": {"<glyph idx>": "②"|""}}"""
    G=json.load(open(f'{DIR}/glyphs.json')); L=json.load(open(f'{DIR}/labels.json'))
    c=collections.Counter()
    for i,g in enumerate(G):
        g['lab']=L['g'].get(str(i),L['k'].get(str(g['k']),''))
        c[g['lab']]+=1
    json.dump(G,open(f'{DIR}/glyphs.json','w')); print(c)
MARKS='㉠-㉻@©®ⓐ-ⓩⒶ-Ⓩ①-⑳'
MARK=re.compile(r'(['+MARKS+r']|(?<![가-힣A-Za-z0-9])[\(（]?[0OoQGDCce기하][\)）]?)[,.]?\s*$')
def mapg():
    G=json.load(open(f'{DIR}/glyphs.json')); W=words(); D=json.load(open(DPATH))
    ks=keys(D); nd=[];mp=[]
    for k in ks:
        t=D[k]['text']
        for i,ch in enumerate(t):
            if KEEP.match(ch): nd.append(ch); mp.append((k,i))
    nd=''.join(nd)
    byp=collections.defaultdict(list)
    for i,w in enumerate(W): byp[w[0]].append(i)
    def ctx_for(g):
        wi=None;tail=''
        for i in byp[g['p']]:
            w=W[i];x0,y0,x1,y1=[v*S for v in w[1:5]]
            if y0-8<=g['y']<=y1 and ((x0-6<=g['x']<=x1 and x1-x0<60) or (x0-6<=g['x']<=x0+8)):
                wi=i; tail=w[5][1:] if len(w[5])>1 else ''; nxt=i+1; break
        if wi is None:
            best=None
            for i in byp[g['p']]:
                w=W[i];x0,y0,x1,y1=[v*S for v in w[1:5]]
                if abs((y0+y1)/2-(g['y']+g['h']/2))<9 and x0>=g['x']+g['w']-4:
                    if best is None or x0<best[0]: best=(x0,i)
            if best is None: return None,None
            nxt=best[1]; wi=nxt
        N=norm(tail+''.join(W[i][5] for i in range(nxt,min(nxt+12,len(W)))))
        P=norm(''.join(W[i][5] for i in range(max(0,wi-8),wi)))
        return P,N
    pspan={}
    for p,idxs in byp.items():
        pt=norm(''.join(W[i][5] for i in idxs)); pos=[]
        for o in range(0,max(1,len(pt)-14),30):
            pr=pt[o:o+14]
            if len(pr)<14: continue
            f=nd.find(pr)
            if f>=0 and nd.find(pr,f+1)<0: pos.append(f-o)
        if len(pos)>=2:
            med=statistics.median(pos); inl=[x for x in pos if abs(x-med)<3000]
            if inl: pspan[p]=(int(min(inl)),int(max(inl))+len(pt))
    print('pages with span',len(pspan),'of',len(byp))
    ps=sorted(pspan)
    def span_for(p):
        if p in pspan: return pspan[p]
        lo=[q for q in ps if q<p]; hi=[q for q in ps if q>p]
        if not lo or not hi: return None
        a=pspan[lo[-1]][1]; b=pspan[hi[0]][0]
        if b<a or b-a>12000: return None
        return (a,b)
    res=[]
    for gi,g in enumerate(G):
        if not g.get('lab'): continue
        P,N=ctx_for(g)
        r=dict(p=g['p'],lab=g['lab'],P=P,N=N,ok=False,gi=gi)
        sp=span_for(g['p'])
        if not N or not sp: res.append(r); continue
        a0,b0=sp; a0=max(0,a0-300); b0=b0+300
        def pscore(c): return difflib.SequenceMatcher(None,nd[max(0,c-9):c],P[-8:]).ratio()
        q=-1
        for L in (12,8,6,4):
            n=N[:L]
            if len(n)<4: continue
            cands=[m.start()+a0 for m in re.finditer(re.escape(n),nd[a0:b0])]
            if len(cands)==1 and L>=6: q=cands[0]; break
            good=[c for c in cands if pscore(c)>0.55]
            if len(good)==1: q=good[0]; break
            if len(good)>1: q=max(good,key=pscore); r['amb']=len(good); break
        if q<0 and len(N)>=10:
            best=(0,-1)
            for c in range(a0,min(b0,len(nd)-12)):
                sc=difflib.SequenceMatcher(None,nd[c:c+12],N[:12]).ratio()*0.7+pscore(c)*0.3
                if sc>best[0]: best=(sc,c)
            if best[0]>=0.72: q=best[1]; r['fuzzy']=round(best[0],2)
        if q<0: res.append(r); continue
        k,ri=mp[q]; t=D[k]['text']; pre=t[max(0,ri-8):ri]
        m=MARK.search(pre)
        r.update(ok=True,key=k,ri=ri,pre=pre,post=t[ri:ri+12],mark=(m.group(1) if m else None),mstart=(ri-len(pre)+m.start(1) if m else None),q=q)
        res.append(r)
    json.dump(res,open(f'{DIR}/map.json','w'),ensure_ascii=False)
    c=collections.Counter()
    for r in res: c['unmatched' if not r['ok'] else ('nomark' if r['mark'] is None else 'mark')]+=1
    print(c)
    c2=collections.Counter((r['mark'],r['lab']) for r in res if r['ok'] and r['mark'])
    for k,v in sorted(c2.items(),key=lambda x:-x[1]): print(v,k)
def apply():
    res=json.load(open(f'{DIR}/map.json')); D=json.load(open(DPATH,encoding='utf-8'))
    INS=os.environ.get('INSERT','0')=='1'
    edits=collections.defaultdict(list)
    INNER=re.compile(r'([㉠-㉻@©®])([^㉠-㉻@©®\n]{0,7})$')
    review=[]
    for r in res:
        if not r['ok']: r['kind']='UNMATCHED'; review.append(r); continue
        k=r['key']; ri=r['ri']; t=D[k]['text']
        if r['mark'] is not None:
            ms=r['mstart']
            if r['mark']==r['lab']: r['kind']='same'; continue
            edits[k].append((ms,ms+len(r['mark']),r['lab'],r))
            if r.get('fuzzy') or r.get('amb') or not re.match('['+MARKS+']',r['mark']): r['kind']='check'; review.append(r)
        else:
            pre=t[max(0,ri-8):ri]; m=INNER.search(pre)
            if m:
                ms=ri-len(pre)+m.start(1); edits[k].append((ms,ms+1,r['lab'],r)); r['kind']='inner'
            else:
                j=ri
                while j>0 and t[j-1] in '「“〈‘"\'': j-=1
                r['kind']='insert'
                if INS: edits[k].append((j,j,r['lab']+' ',r))
                else: r['after']=(t[max(0,j-10):j]+'【+'+r['lab']+'】'+t[j:j+14]).replace('\n','⏎')
            review.append(r)
    n=0;conf=0
    for k,es in edits.items():
        t=D[k]['text']; es.sort(key=lambda e:e[0]); out=[];last=0;seen={}
        for s,e,new,r in es:
            if s<last or s in seen:
                conf+=1; r['kind']='conflict'; r['after']=(t[max(0,s-10):s]+'【'+new+'/'+str(seen.get(s))+'】'+t[e:e+14]).replace('\n','⏎')
                if r not in review: review.append(r)
                continue
            seen[s]=new
            out.append(t[last:s]); out.append(new); last=e; n+=1
            r['after']=(t[max(0,s-10):s]+'【'+t[s:e]+'→'+new+'】'+t[e:e+14]).replace('\n','⏎')
        out.append(t[last:]); D[k]['text']=''.join(out)
    print('edits',n,'conflicts',conf,'review',len(review))
    json.dump(D,open(f'{DIR}/cases_new.json','w'),ensure_ascii=False)
    json.dump(review,open(f'{DIR}/review.json','w'),ensure_ascii=False)
    json.dump(res,open(f'{DIR}/map_applied.json','w'),ensure_ascii=False)
    tot=collections.Counter()
    for k in keys(D):
        for m in re.finditer(r'[㉠-㉻@©®]|\(기|\(하|(?<=\n)기 ',D[k]['text']): tot[m.group()]+=1
    print('left',sum(tot.values()),tot.most_common())
def gstrip(G,gi,label,cache={}):
    g=G[gi]
    if g['p'] not in cache: cache.clear(); cache[g['p']]=cv2.imread(pg(g['p']),0)
    im=cache[g['p']]
    y0=max(0,g['y']-8); y1=min(im.shape[0],g['y']+g['h']+8)
    x0=max(0,g['x']-330); x1=min(im.shape[1],g['x']+560)
    st=im[y0:y1,x0:x1].copy()
    cv2.rectangle(st,(g['x']-x0-2,g['y']-y0-2),(g['x']-x0+g['w']+2,g['y']-y0+g['h']+2),0,1)
    H=SMAX+16
    row=np.full((H,960),255,np.uint8); row[:min(H,st.shape[0]),70:70+st.shape[1]]=st[:H]
    cv2.putText(row,str(label),(2,24),cv2.FONT_HERSHEY_SIMPLEX,0.6,0,2)
    return row
def strips(kinds=None,per=30):
    G=json.load(open(f'{DIR}/glyphs.json')); rv=json.load(open(f'{DIR}/review.json'))
    for f in glob.glob(f'{DIR}/rv_*.png'): os.remove(f)
    out=[]
    for n,r in enumerate(rv):
        if kinds and r.get('kind') not in kinds: continue
        out.append(gstrip(G,r['gi'],n))
        print(n,'p%d'%r['p'],r.get('key'),r['lab'],r.get('kind'),r.get('after') or (str(r['P'])[-8:]+'|'+str(r['N'])[:12]))
    for i in range(0,len(out),per): cv2.imwrite(f'{DIR}/rv_{i//per}.png',np.vstack(out[i:i+per]))
if __name__=='__main__':
    c=sys.argv[1]
    if c=='detect': detect()
    elif c=='cluster': cluster(int(sys.argv[2]))
    elif c=='mont': mont([int(k) for k in sys.argv[3:]],sys.argv[2])
    elif c=='label': label()
    elif c=='map': mapg()
    elif c=='apply': apply()
    elif c=='strips': strips(sys.argv[2:] or None)
