import sys,os,json,cv2,numpy as np
BK=sys.argv[1]; os.environ['BK']=BK
from wm import *
items=json.load(open(f'{DIR}/items.json')); out=[]
up=int(os.environ.get('UP','1'))
for a in sys.argv[2:]:
    it=items[int(a)]; im=cv2.imread(pg(it['p']),0); xe=int(it['xe']); yc=int(it['yc']); lh=int(it['lh'])
    y0=max(0,yc-lh//2-8-up*int(lh*1.7)); y1=yc+lh//2+10
    st=im[y0:y1,:]; st=cv2.resize(st,None,fx=1.2,fy=1.2,interpolation=cv2.INTER_CUBIC)
    row=np.full((st.shape[0]+4,1400),255,np.uint8); row[:st.shape[0],50:50+st.shape[1]]=st
    cv2.putText(row,a,(0,20),cv2.FONT_HERSHEY_SIMPLEX,0.5,0,1); out.append(row)
cv2.imwrite(f'{DIR}/z.png',np.vstack(out))
