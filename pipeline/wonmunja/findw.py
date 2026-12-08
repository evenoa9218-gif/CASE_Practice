import sys,os,json,cv2,numpy as np
BK=sys.argv[1]; os.environ['BK']=BK
from wm import *
W=words(); a,b=int(sys.argv[2]),int(sys.argv[3]); out=[]
for q in sys.argv[4:]:
    for i,w in enumerate(W):
        if a<=w[0]<=b and q in norm(w[5]):
            im=cv2.imread(pg(w[0]),0); y0=int(w[2]*S)-10; y1=int(w[4]*S)+10; x=int(w[1]*S)
            st=im[max(0,y0):y1,max(0,x-300):x+600]; row=np.full((st.shape[0]+2,980),255,np.uint8); row[:st.shape[0],70:70+st.shape[1]]=st
            cv2.putText(row,'p%d'%w[0],(0,20),cv2.FONT_HERSHEY_SIMPLEX,0.5,0,1); out.append(row); print(w[0],' '.join(x[5] for x in W[i-3:i+6]))
h=max(r.shape[0] for r in out)
cv2.imwrite(f'{DIR}/f.png',np.vstack([np.pad(r,((0,h-r.shape[0]),(0,0)),constant_values=255) for r in out]))
