import sys,os,json,cv2,numpy as np,re
BK=sys.argv[1]; os.environ['BK']=BK
from wm import *
K2=re.compile(r'[0-9가-힣]')
W=words(); items=json.load(open(f'{DIR}/items.json')); out=[]
only=set(int(a) for a in sys.argv[2:])
for i,it in enumerate(items):
    if 'wi' in it and i not in only: continue
    if only and i not in only: continue
    ps=[x['p'] for x in items if x['key']==it['key'] and 'p' in x]
    if not ps:
        ps=[x['p'] for x in items[max(0,i-30):i+30] if 'p' in x]
    if not ps: print(i,'no page'); continue
    a,b=min(ps)-1,max(ps)+1
    # split N into candidate hangul words from ctx after mark
    aft=it['ctx'].split('】',1)[1]; ws=[w for w in re.findall(r'[가-힣]{2,}',aft)][:3]
    n=0
    for q in ws:
        for wi,w in enumerate(W):
            if a<=w[0]<=b and q[:4] in w[5]:
                im=cv2.imread(pg(w[0]),0); y0=int(w[2]*S)-10; y1=int(w[4]*S)+10; x=int(w[1]*S)
                st=im[max(0,y0):y1,max(0,x-420):x+500]; row=np.full((46,1000),255,np.uint8); h=min(46,st.shape[0]); row[:h,80:80+st.shape[1]]=st[:h]
                cv2.putText(row,'%d'%i,(0,20),cv2.FONT_HERSHEY_SIMPLEX,0.5,0,1); out.append(row); n+=1
                if n>=3: break
        if n: break
    print(i,it['key'],a,b,it['ctx'],n)
for k in range(0,len(out),30): cv2.imwrite(f'{DIR}/u_{k//30}.png',np.vstack(out[k:k+30]))
