import sys,os,json,cv2,numpy as np
BK=sys.argv[1]; os.environ['BK']=BK
for l in open(f'/tmp/bk/{BK}/env'):
    if '=' in l and not l.startswith('SUS'): k,v=l.strip().split('=',1); os.environ[k]=v
from wm import *
items=json.load(open(f'{DIR}/items.json')); L=json.load(open(f'{DIR}/labels.json')); out=[]
ids=[int(a) for a in sys.argv[3:]] or [i for i,x in enumerate(items) if x.get('atprev')]
for a in ids:
    it=items[a]; im=cv2.imread(pg(it['p']),0); xe=int(it['xe']); yc=int(it['yc']); lh=int(it['lh'])
    y0=max(0,yc-lh//2-6-int(lh*1.75)); y1=yc+lh//2+8
    st=im[y0:y1,:]; f=1100/st.shape[1]; st=cv2.resize(st,None,fx=f,fy=f,interpolation=cv2.INTER_AREA)
    cv2.line(st,(int(xe*f),st.shape[0]-4),(int(xe*f),st.shape[0]),0,2)
    row=np.full((st.shape[0]+6,1200),255,np.uint8); row[:st.shape[0],100:100+st.shape[1]]=st
    lab=L['i'].get(str(a)) or L['k'].get(str(it.get('k')),'?')
    n={'①':'1','②':'2','③':'3','④':'4','⑤':'5','⑥':'6','⑦':'7','⑧':'8','Ⓐ':'A','Ⓑ':'B','Ⓒ':'C','Ⓓ':'D','(2)':'(2)','=':'=','':'-'}.get(lab,lab if lab.isascii() else '?')
    cv2.putText(row,str(a),(0,18),cv2.FONT_HERSHEY_SIMPLEX,0.5,0,1); cv2.putText(row,'->'+n,(0,44),cv2.FONT_HERSHEY_SIMPLEX,0.7,0,2); out.append(row)
    print(a,lab,it['ctx'])
per=int(sys.argv[2])
for k in range(0,len(out),per): cv2.imwrite(f'{DIR}/zz_{k//per}.png',np.vstack(out[k:k+per]))
