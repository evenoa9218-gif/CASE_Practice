import sys,os,json,cv2,numpy as np
BK=sys.argv[1]; os.environ['BK']=BK
for l in open(f'/tmp/bk/{BK}/env'):
    if '=' in l and not l.startswith('SUS'): k,v=l.strip().split('=',1); os.environ[k]=v
from wm import *
items=json.load(open(f'{DIR}/items.json')); L=json.load(open(f'{DIR}/labels2.json')); bad=json.load(open(f'{DIR}/bad.json')); segs=json.load(open(f'{DIR}/segs.json'))
mode=sys.argv[2]; per=int(sys.argv[3])
if mode=='ok': ids=sorted(int(i) for i in L['i'])
else:
    bs={s for s,*_ in bad}; ids=[i for i,it in enumerate(items) if it['sid'] in bs and 'g' in it]
out=[]
for a in ids:
    it=items[a]; im=cv2.imread(pg(it['p']),0); xe=int(it['xe']); yc=int(it['yc']); lh=int(it['lh'])
    y0=max(0,yc-lh//2-6-int(lh*1.2)); y1=yc+lh//2+8
    st=im[y0:y1,:]; f=1100/st.shape[1]; st=cv2.resize(st,None,fx=f,fy=f,interpolation=cv2.INTER_AREA)
    g=it['g']; cv2.rectangle(st,(int(g['x']*f)-2,int((g['y']-y0)*f)-2),(int((g['x']+g['w'])*f)+2,int((g['y']-y0+g['h'])*f)+2),0,1)
    row=np.full((st.shape[0]+6,1200),255,np.uint8); row[:st.shape[0],100:100+st.shape[1]]=st
    lab=L['i'].get(str(a),'?'); n='?' if lab=='?' else str('①②③④⑤⑥⑦⑧⑨⑩'.index(lab)+1)
    cv2.putText(row,str(a),(0,18),cv2.FONT_HERSHEY_SIMPLEX,0.5,0,1); cv2.putText(row,'s%d'%it['sid'],(0,36),cv2.FONT_HERSHEY_SIMPLEX,0.5,0,1); cv2.putText(row,'->'+n,(0,58),cv2.FONT_HERSHEY_SIMPLEX,0.7,0,2); out.append(row)
    print(a,'s%d'%it['sid'],lab,it['ctx'])
for f in __import__('glob').glob(f'{DIR}/z3{mode}_*.png'): os.remove(f)
for k in range(0,len(out),per): cv2.imwrite(f'{DIR}/z3{mode}_{k//per}.png',np.vstack(out[k:k+per]))
print(len(out))
