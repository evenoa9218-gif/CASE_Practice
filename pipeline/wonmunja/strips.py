import json,cv2,numpy as np,sys
G=json.load(open('/tmp/ins/glyphs.json'))
def strips(items,prefix,per=30):
    # items: list of (idx_label, gi)
    out=[];txt=[]
    for n,(lab,gi) in enumerate(items):
        g=G[gi]; im=cv2.imread('/tmp/ins/pg/p-%03d.pgm'%g['p'],0)
        y0=max(0,g['y']-8); y1=min(im.shape[0],g['y']+g['h']+8)
        x0=max(0,g['x']-330); x1=min(im.shape[1],g['x']+560)
        st=im[y0:y1,x0:x1].copy()
        cv2.rectangle(st,(g['x']-x0-2,g['y']-y0-2),(g['x']-x0+g['w']+2,g['y']-y0+g['h']+2),0,1)
        row=np.full((36,950),255,np.uint8); row[:min(36,st.shape[0]),60:60+st.shape[1]]=st[:36]
        cv2.putText(row,str(lab),(2,24),cv2.FONT_HERSHEY_SIMPLEX,0.6,0,2)
        out.append(row)
    for i in range(0,len(out),per):
        cv2.imwrite(f'{prefix}_{i//per}.png',np.vstack(out[i:i+per]))
if __name__=='__main__':
    rv=json.load(open('/tmp/ins/review.json'))
    items=[(n,r['gi']) for n,r in enumerate(rv)]
    strips(items,'/tmp/ins/rv')
    for n,r in enumerate(rv):
        print(n,'p%d'%r['p'],r.get('key'),r['lab'],r.get('kind') or ('UNMATCHED' if not r['ok'] else 'fz'),r.get('after') or (str(r['P'])[-8:]+'|'+str(r['N'])[:12]))
