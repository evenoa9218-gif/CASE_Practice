import cv2,numpy as np,json,sys
G=json.load(open('/tmp/ins/glyphs.json'))
def mont(idx,path,per=30,label=True,size=44):
    rows=[]
    for r in range(0,len(idx),per):
        row=np.full((size+ (14 if label else 0),per*(size+2)),255,np.uint8)
        for j,i in enumerate(idx[r:r+per]):
            c=cv2.resize(np.array(G[i]['img'],np.uint8).reshape(32,32),(size,size),interpolation=cv2.INTER_CUBIC)
            row[:size,j*(size+2):j*(size+2)+size]=c
            if label: cv2.putText(row,str(i),(j*(size+2),size+11),cv2.FONT_HERSHEY_SIMPLEX,0.36,0,1)
        rows.append(row)
    cv2.imwrite(path,np.vstack(rows))
if __name__=='__main__':
    ks=[int(k) for k in sys.argv[2:]]
    idx=[i for i,g in enumerate(G) if g['k'] in ks]
    mont(idx,sys.argv[1]); print(len(idx))
