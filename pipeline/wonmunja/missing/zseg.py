import sys,os,json,cv2,numpy as np
BK=sys.argv[1]; os.environ['BK']=BK
for l in open(f'/tmp/bk/{BK}/env'):
    if '=' in l and not l.startswith('SUS'): k,v=l.strip().split('=',1); os.environ[k]=v
from wm import *
items=json.load(open(f'{DIR}/items.json')); segs=json.load(open(f'{DIR}/segs.json'))
sids=[int(x) for x in sys.argv[3:]]; out=[]
for s in sids:
    ii=[it for it in items if it['sid']==s and 'p' in it and 'yc' in it]
    print('s%d'%s,segs[s]['key'],segs[s]['ctx'].replace('\n','⏎'))
    if not ii: print('   (no located)'); continue
    lines=[]
    for it in ii:
        if not any(p==it['p'] and abs(y-it['yc'])<it['lh']*0.6 for p,y,_ in lines): lines.append((it['p'],it['yc'],it['lh']))
    hd=np.full((22,1200),225,np.uint8); cv2.putText(hd,'s%d'%s,(4,16),cv2.FONT_HERSHEY_SIMPLEX,0.55,0,2); out.append(hd)
    for p,yc,lh in lines[:6]:
        im=cv2.imread(pg(p),0); y0=int(max(0,yc-lh/2-6)); y1=int(yc+lh/2+6)
        st=im[y0:y1,:]; f=1180/st.shape[1]; st=cv2.resize(st,None,fx=f,fy=f,interpolation=cv2.INTER_AREA)
        row=np.full((st.shape[0],1200),255,np.uint8); row[:,10:10+st.shape[1]]=st; out.append(row)
cv2.imwrite(f'{DIR}/zseg.png',np.vstack(out)); print('rows',len(out))
