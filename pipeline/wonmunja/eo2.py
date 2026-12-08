import easyocr,sys,json,os,torch,warnings
warnings.filterwarnings('ignore')
torch.set_num_threads(2)
ps=json.load(open('/tmp/bk/pa/prio.json'))[int(sys.argv[1])::2]
r=easyocr.Reader(['ko','en'],gpu=False,verbose=False)
for p in ps:
    out=f'/tmp/bk/pa/ocr/{p:04d}.json'
    if os.path.exists(out): continue
    res=r.readtext(f'/tmp/bk/pa/pg/p-{p:04d}.pgm',paragraph=False,batch_size=16)
    json.dump([[float(bx[0][0]),float(bx[0][1]),float(bx[2][0]),float(bx[2][1]),tx] for bx,tx,c in res],open(out+'.tmp','w'),ensure_ascii=False); os.rename(out+'.tmp',out)
