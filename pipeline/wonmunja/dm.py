import os,sys,json,re,collections,difflib,cv2,numpy as np,glob
sys.path.insert(0,'/tmp/work')
from wm import *
SUS=os.environ.get('SUS','[㉠-㉻@©®]|[(（]기|[(（]하')
def circ(bw,g,X0,Y0,minbins=26):
    n,lab,st,cen=cv2.connectedComponentsWithStats(bw,8); out=[]
    for i in range(1,n):
        x,y,w,h,a=st[i]
        if not(SMIN-2<=w<=SMAX+2 and SMIN-2<=h<=SMAX+2) or abs(w-h)>5: continue
        m=(lab[y:y+h,x:x+w]==i); cy,cx=(h-1)/2,(w-1)/2; R=(w+h)/4
        yy,xx=np.nonzero(m); r=np.hypot(yy-cy,xx-cx); ang=np.arctan2(yy-cy,xx-cx); ring=r>0.78*R
        bins=np.unique(((ang[ring]+np.pi)/(2*np.pi)*36).astype(int)%36)
        if len(bins)<minbins: continue
        sub=bw[y:y+h,x:x+w]; Y,X=np.mgrid[0:h,0:w]; inner=np.hypot(Y-cy,X-cx)<0.62*R
        if int(sub[inner].sum())<4: continue
        out.append((int(x)+X0,int(y)+Y0,int(w),int(h)))
    return out
K2=re.compile(r'[0-9가-힣]')
def dmap():
    import bisect
    W=words(); D=json.load(open(DPATH)); ks=keys(D)
    tl=[];tm=[]
    for wi,w in enumerate(W):
        for ci,ch in enumerate(w[5]):
            if K2.match(ch): tl.append(ch); tm.append((wi,ci))
    tl=''.join(tl)
    R=lambda a,b: difflib.SequenceMatcher(None,a,b).ratio()
    items=[]; rx=re.compile(SUS)
    for k in ks:
        t=D[k]['text']; nt=[];nm=[]
        for i,ch in enumerate(t):
            if K2.match(ch): nt.append(ch); nm.append(i)
        nt=''.join(nt)
        anc=[]
        for o in range(0,len(nt)-16,24):
            f=tl.find(nt[o:o+16])
            if f>=0 and tl.find(nt[o:o+16],f+1)<0: anc.append((o,f))
        # keep monotone anchors (longest increasing run by median filter)
        if len(anc)>4:
            import statistics
            dd=[f-o for o,f in anc]; good=[]
            for n,(o,f) in enumerate(anc):
                loc=dd[max(0,n-3):n+4]; med=statistics.median(loc)
                if abs((f-o)-med)<1500: good.append((o,f))
            anc=good
        ao=[a[0] for a in anc]
        kit=[]
        for m in rx.finditer(t):
            e=m.end(); j=bisect.bisect_left(nm,e)
            N=nt[j:j+14]; P=nt[max(0,j-10):j]
            it=dict(key=k,ms=m.start(),me=e,mark=m.group(),N=N,P=P,j=j,ctx=(t[max(0,m.start()-10):m.start()]+'【'+m.group()+'】'+t[e:e+14]).replace('\n','⏎'))
            kit.append(it); items.append(it)
            if not anc: continue
            n=bisect.bisect_left(ao,j); lo_a=anc[n-1] if n>0 else None; hi_a=anc[n] if n<len(anc) else None
            lo=(lo_a[1] if lo_a else hi_a[1]-(hi_a[0]-j)-600); hi=(hi_a[1]+16 if hi_a else lo_a[1]+(j-lo_a[0])+600)
            lo=max(0,lo-30); it['rng']=(lo,hi)
        # pass 1 exact
        for it in kit:
            if 'rng' not in it: continue
            lo,hi=it['rng']; N=it['N'];P=it['P']
            for L in (14,10,7):
                n=N[:L]
                if len(n)<7: continue
                c=[x.start()+lo for x in re.finditer(re.escape(n),tl[lo:hi])]
                if c:
                    q=max(c,key=lambda x:R(tl[max(0,x-10):x],P)); pr=R(tl[max(0,q-10):q],P)
                    if len(c)==1 or pr>=0.7: it['q']=q; it['conf']=round(min(1.0,0.5+pr/2) if len(c)==1 else pr,2)
                    break
        # pass 2 fuzzy between located neighbours
        for n,it in enumerate(kit):
            if 'q' in it or 'rng' not in it: continue
            lo,hi=it['rng']
            for a in range(n-1,-1,-1):
                if 'q' in kit[a] and kit[a]['conf']>=0.8: lo=max(lo,kit[a]['q']); break
            for a in range(n+1,len(kit)):
                if 'q' in kit[a] and kit[a]['conf']>=0.8: hi=min(hi,kit[a]['q']+2); break
            N=it['N'];P=it['P']; best=(0,-1,0)
            if len(N)<6: continue
            for x in range(lo,min(hi,len(tl)-8)):
                if tl[x:x+2]!=N[:2] and tl[x+1:x+3]!=N[1:3] and tl[x+2:x+4]!=N[2:4]: continue
                rn=R(tl[x:x+len(N)],N); sc=rn*0.65+R(tl[max(0,x-10):x],P)*0.35
                if sc>best[0]: best=(sc,x,rn)
            if best[0]>=0.6 and best[2]>=0.6: it['q']=best[1]; it['conf']=round(best[0],2); it['fz']=1
        for it in kit:
            if 'q' not in it: continue
            q=it['q']; wi,ci=tm[q]; w=W[wi]; it.update(wi=wi,ci=ci,p=w[0],tok=w[5])
            it['first']=bool(ci==0 and wi>0 and (W[wi-1][0]!=w[0] or abs(W[wi-1][2]-w[2])>0.6*(w[4]-w[2])))
            if it['first'] and W[wi-1][0]==w[0]: it['prev']=[W[wi-1][3]*S,(W[wi-1][2]+W[wi-1][4])/2*S]
    json.dump(items,open(f'{DIR}/items.json','w'),ensure_ascii=False)
    print(len(items),'located',sum('wi' in i for i in items),'conf>=.6',sum(i.get('conf',0)>=0.6 for i in items))
def dglyph():
    W=words(); items=json.load(open(f'{DIR}/items.json')); DD=json.load(open(DPATH))
    cache={}
    for it in items:
        it.pop('g',None); it.pop('atprev',None); it.pop('k',None)
        if 'wi' not in it: continue
        w=W[it['wi']]; p=w[0]
        if p not in cache: cache.clear(); cache[p]=cv2.imread(pg(p),0)
        im=cache[p]
        x0,y0,x1,y1=[v*S for v in w[1:5]]; lh=y1-y0
        tok=w[5]; ci=it['ci']
        t=DD[it['key']]['text']; h=0; e=it['me']
        while e<len(t) and not K2.match(t[e]):
            if not t[e].isspace(): h+=1
            e+=1
        if h>6: h=0
        if ci-h>=0: xe=x0+(x1-x0)*(ci-h)/max(1,len(tok))
        else:
            rem=h-ci; xe=x0
            if it['wi']>0 and W[it['wi']-1][0]==p and abs(W[it['wi']-1][2]-w[2])<0.6*(w[4]-w[2]):
                w2=W[it['wi']-1]; l2=len(w2[5])
                if rem<=l2: xe=(w2[1]+(w2[3]-w2[1])*(l2-rem)/l2)*S
        it['xe']=xe; it['yc']=(y0+y1)/2; it['lh']=lh
        X0=int(max(0,xe-2.6*lh)); X1=int(min(im.shape[1],xe+1.0*lh)); Y0=int(max(0,y0-10)); Y1=int(min(im.shape[0],y1+10))
        if X1-X0<8 or Y1-Y0<8: continue
        win=im[Y0:Y1,X0:X1]; bg=float(np.percentile(win,85)); th=min(TH,bg-(255-TH))
        bw=(win<th).astype(np.uint8)
        cs=circ(bw,None,X0,Y0)
        best=min(cs,key=lambda c:abs((c[0]+c[2])-(xe-2))) if cs else None
        if best is not None and abs(best[0]+best[2]-xe)>float(os.environ.get('TOL','1.3'))*lh: best=None
        if best is None and it.get('prev'):
            px,py=it['prev']; X0=int(max(0,px-1.7*lh)); X1=int(min(im.shape[1],px+2.4*lh)); Y0=int(max(0,py-lh/2-10)); Y1=int(min(im.shape[0],py+lh/2+10))
            if X1-X0>8:
                win=im[Y0:Y1,X0:X1]; bg=float(np.percentile(win,85)); th=min(TH,bg-(255-TH))
                cs=circ((win<th).astype(np.uint8),None,X0,Y0)
                if cs: best=max(cs,key=lambda c:c[0]); it['atprev']=1
        if best is None or it.get('conf',0)<0.6: continue
        x,y,w_,h_=best; pad=3
        crop=im[max(0,y-pad):y+h_+pad,max(0,x-pad):x+w_+pad]
        crop=np.clip(crop.astype(np.float32)+(255-bg),0,255).astype(np.uint8)
        it['g']=dict(x=x,y=y,w=w_,h=h_,off=round(float(best[0]+best[2]-xe),1),img=cv2.resize(crop,(32,32),interpolation=cv2.INTER_AREA).flatten().tolist())
    json.dump(items,open(f'{DIR}/items.json','w'),ensure_ascii=False)
    print('with glyph',sum('g' in i for i in items),'located no glyph',sum('wi' in i and 'g' not in i for i in items),'unlocated',sum('wi' not in i for i in items))
def dcluster(K):
    items=json.load(open(f'{DIR}/items.json')); idx=[i for i,it in enumerate(items) if 'g' in it]
    X=np.array([items[i]['g']['img'] for i in idx],dtype=np.float32).reshape(-1,32,32)
    Y,Xg=np.mgrid[0:32,0:32]; inner=(np.hypot(Y-15.5,Xg-15.5)<10.2)
    F=np.array([(255-x)[inner] for x in X],dtype=np.float32); F=(F-F.mean(1,keepdims=True))/(F.std(1,keepdims=True)+1e-6)
    cv2.setRNGSeed(1)
    _,lab,cen=cv2.kmeans(F,K,None,(cv2.TERM_CRITERIA_EPS+cv2.TERM_CRITERIA_MAX_ITER,100,1e-4),8,cv2.KMEANS_PP_CENTERS)
    lab=lab.flatten(); dist=np.linalg.norm(F-cen[lab],axis=1)
    for n,i in enumerate(idx): items[i]['k']=int(lab[n]); items[i]['d']=float(dist[n])
    json.dump(items,open(f'{DIR}/items.json','w'),ensure_ascii=False)
    for f in glob.glob(f'{DIR}/dc_*.png'): os.remove(f)
    order=sorted(range(K),key=lambda k:-np.sum(lab==k)); PER=38; rows=[]
    for k in order:
        ii=np.nonzero(lab==k)[0]; ii=ii[np.argsort(dist[ii])]
        show=list(ii[:PER//2])+list(ii[-(PER//2):]) if len(ii)>PER else list(ii)
        print(k,len(ii),collections.Counter(items[idx[n]]['mark'] for n in ii).most_common(4))
        row=np.full((40,70+PER*42),255,np.uint8); cv2.putText(row,str(k),(2,28),cv2.FONT_HERSHEY_SIMPLEX,0.7,0,2)
        for j,n in enumerate(show): row[:,70+j*42:70+j*42+40]=cv2.resize(X[n].astype(np.uint8),(40,40),interpolation=cv2.INTER_CUBIC)
        rows.append(row); rows.append(np.full((4,row.shape[1]),200,np.uint8))
    for n in range(0,len(rows),44): cv2.imwrite(f'{DIR}/dc_{n//44}.png',np.vstack(rows[n:n+44]))
def dmont(sel,path,per=24,size=52):
    items=json.load(open(f'{DIR}/items.json'))
    idx=[i for i,it in enumerate(items) if 'g' in it and sel(it)]
    rows=[]
    for k in sorted(set(items[i]['k'] for i in idx)):
        ii=sorted([i for i in idx if items[i]['k']==k],key=lambda i:items[i]['d'])
        hd=np.full((20,per*(size+2)),225,np.uint8); cv2.putText(hd,'cluster %d  n=%d'%(k,len(ii)),(4,15),cv2.FONT_HERSHEY_SIMPLEX,0.5,0,1); rows.append(hd)
        for r in range(0,len(ii),per):
            row=np.full((size+16,per*(size+2)),255,np.uint8)
            for j,i in enumerate(ii[r:r+per]):
                row[:size,j*(size+2):j*(size+2)+size]=cv2.resize(np.array(items[i]['g']['img'],np.uint8).reshape(32,32),(size,size),interpolation=cv2.INTER_CUBIC)
                cv2.putText(row,str(i),(j*(size+2)+2,size+13),cv2.FONT_HERSHEY_SIMPLEX,0.45,0,1)
            rows.append(row)
    for f in glob.glob(f'{path}_*.png'): os.remove(f)
    out=[];cur=[];h=0
    for r in rows:
        if h+r.shape[0]>1500: out.append(cur);cur=[];h=0
        cur.append(r);h+=r.shape[0]
    if cur: out.append(cur)
    for n,c in enumerate(out): cv2.imwrite(f'{path}_{n}.png',np.vstack(c))
    print(len(idx),'glyphs',len(out),'files')
def dstrips(sel,path,per=28):
    W=words(); items=json.load(open(f'{DIR}/items.json')); out=[]; cache={}
    for f in glob.glob(f'{path}_*.png'): os.remove(f)
    for i,it in enumerate(items):
        if 'wi' not in it or not sel(it): continue
        p=it['p']
        if p not in cache: cache.clear(); cache[p]=cv2.imread(pg(p),0)
        im=cache[p]; xe=int(it['xe']); yc=int(it['yc']); hh=int(it['lh']/2)+9
        H=44; row=np.full((H,1000),255,np.uint8)
        if it.get('prev'):
            px,py=int(it['prev'][0]),int(it['prev'][1])
            a=im[max(0,py-hh):py+hh,max(0,px-330):px+90]; h=min(H,a.shape[0]); row[:h,76:76+a.shape[1]]=a[:h]
            row[:,500:503]=0
            b=im[max(0,yc-hh):yc+hh,max(0,xe-40):xe+420]; h=min(H,b.shape[0]); row[:h,510:510+b.shape[1]]=b[:h]
        else:
            x0=max(0,xe-300); x1=min(im.shape[1],xe+560); st=im[max(0,yc-hh):yc+hh,x0:x1].copy()
            cv2.line(st,(xe-x0,0),(xe-x0,5),0,2)
            h=min(H,st.shape[0]); row[:h,76:76+st.shape[1]]=st[:h]
        cv2.putText(row,str(i),(2,26),cv2.FONT_HERSHEY_SIMPLEX,0.55,0,2); out.append(row)
        print(i,it['key'],it.get('conf'),it['ctx'])
    for n in range(0,len(out),per): cv2.imwrite(f'{path}_{n//per}.png',np.vstack(out[n:n+per]))
    print(len(out),'strips')
if __name__=='__main__':
    c=sys.argv[1]
    if c=='map': dmap(); dglyph()
    elif c=='glyph': dglyph()
    elif c=='cluster': dcluster(int(sys.argv[2]))
def dapply(write=False):
    """labels.json: {"k":{cluster:label}, "i":{item idx:label}, "x":[[key,old,new]]}; label '' = leave, '=' keep"""
    items=json.load(open(f'{DIR}/items.json')); L=json.load(open(f'{DIR}/labels.json'))
    D=json.load(open(DPATH,encoding='utf-8')); ed=collections.defaultdict(list); c=collections.Counter(); left=[]
    xs=collections.defaultdict(list)
    for k,a,b in L.get('x',[]):
        t=D[k]['text']; assert t.count(a)==1,(k,a,t.count(a)); s0=t.index(a); xs[k].append((s0,s0+len(a))); ed[k].append((s0,s0+len(a),b)); c[('x',a,b)]+=1
    for i,it in enumerate(items):
        if any(s0<=it['ms']<e0 for s0,e0 in xs.get(it['key'],[])): c['(in custom)']+=1; continue
        lab=L['i'].get(str(i))
        if lab is None and 'k' in it: lab=L['k'].get(str(it['k']))
        if not lab: left.append(i); c['(left)']+=1; continue
        if lab=='=' or lab==it['mark']: c['(same)']+=1; continue
        if lab.endswith(')') and len(lab)>1 and D[it['key']]['text'][it['me']:it['me']+1] in (')','）'): lab=lab[:-1]
        ed[it['key']].append((it['ms'],it['me'],lab)); c[(it['mark'],lab)]+=1
    for k,es in ed.items():
        t=D[k]['text']
        for s0,e0,new in sorted(es,reverse=True): t=t[:s0]+new+t[e0:]
        D[k]['text']=t
    print(sum(v for k,v in c.items() if isinstance(k,tuple)),'edits')
    for k,v in c.most_common(): print(' ',v,k)
    json.dump(left,open(f'{DIR}/left.json','w'))
    if write:
        open(DPATH,'w',encoding='utf-8').write(json.dumps(D,ensure_ascii=False)); print('written')
if __name__=='__main__':
    if c=='apply': dapply(len(sys.argv)>2 and sys.argv[2]=='write')
    elif c=='mont':
        ks=set(int(x) for x in sys.argv[2:]); dmont((lambda it: it['k'] in ks) if ks else (lambda it:True),DIR+'/m')
    elif c=='strips':
        items=json.load(open(f'{DIR}/items.json'))
        if sys.argv[2]=='noglyph': dstrips(lambda it:'g' not in it,DIR+'/s')
        elif sys.argv[2]=='weak': dstrips(lambda it:'g' in it and it.get('conf',1)<float(sys.argv[3]),DIR+'/s')
        else:
            ids=set(int(x) for x in sys.argv[2:]); sel={id(0)}
            want=[items[i]['key']+':'+str(items[i]['ms']) for i in ids]
            dstrips(lambda it: it['key']+':'+str(it['ms']) in want,DIR+'/s')
    elif c=='unloc':
        items=json.load(open(f'{DIR}/items.json'))
        for i,it in enumerate(items):
            if 'wi' not in it: print(i,it['key'],it['ctx'],'|',it['N'])
