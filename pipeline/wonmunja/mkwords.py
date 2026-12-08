import json,glob,os
S=50/72; W=[]
for f in sorted(glob.glob('/tmp/bk/pa/ocr/*.json')):
    p=int(os.path.basename(f)[:4]); boxes=json.load(open(f))
    # reading order: group into lines by y centre, then x
    boxes.sort(key=lambda b:((b[1]+b[3])/2,b[0])); lines=[]
    for b in boxes:
        yc=(b[1]+b[3])/2
        if lines and abs(lines[-1][0]-yc)<0.5*(b[3]-b[1]): lines[-1][1].append(b)
        else: lines.append([yc,[b]])
    for yc,bs in lines:
        for b in sorted(bs,key=lambda b:b[0]): W.append([p,b[0]/S,b[1]/S,b[2]/S,b[3]/S,b[4]])
json.dump(W,open('/tmp/bk/pa/words.json','w'),ensure_ascii=False); print(len(W))
