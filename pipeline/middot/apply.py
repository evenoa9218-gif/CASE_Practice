"""사례집 글의 「 . 」(가운뎃점·쌍점·로마 숫자가 마침표로 읽힌 자리)를 쪽 그림 대조 결과대로 고친다.
decisions.json: {책키: {후보번호: 동작}} — 후보 번호는 find() 가 매기는 순서(책별, 사례 키 순·글 안 위치 순).
동작: I(앞에 줄바꿈+「Ⅰ.」) 1(줄바꿈+「1.」) SP(앞 빈칸만 지움, 숫자·로마 머리) C(「 : 」) X(점 지움) D(「·」) WI(「 Ⅰ.」) S(그대로)"""
import re,json,sys
pat=re.compile(r'([가-힣A-Za-z0-9)」]{1,12}) \. ?([가-힣]{1,12})')
def find(d,bookkey):
    out=[]
    for k,v in d.items():
        if v['author']+'|'+v['book']!=bookkey: continue
        t=v.get('text','')
        for m in pat.finditer(t):
            if re.search(r'(다|요|음|함|임|됨|\))$',m.group(1)): continue
            out.append((k,m))
    return out
def act(t,m,a):
    s,e=m.end(1),m.start(2)   # 「 . 」 또는 「 .」 구간
    g1=m.group(1)
    if a=='SP': return t[:s]+'.'+(' ' if t[e-1]==' ' else '')+t[e:]
    if a=='I':  return t[:s]+'\nⅠ. '+t[e:]
    if a=='1':  return t[:s]+'\n1. '+t[e:]
    if a=='C':  return t[:s]+' : '+t[e:]
    if a=='X':  return t[:s]+' '+t[e:]
    if a=='D':  return t[:s]+'·'+t[e:]
    if a=='J':  return t[:s]+t[e:]   # 「신뢰 .보호원칙」처럼 낱말 사이에 낀 점
    if a=='RI': return t[:m.start(1)]+'Ⅰ. '+t[e:]   # 「1 . 논점의 정리」의 1·I 는 Ⅰ 오독
    if a=='WI': return t[:m.start(1)]+'Ⅰ.'+t[e:]   # 「위 1 .에서」→「위 Ⅰ.에서」
    return t
if __name__=='__main__':
    path,bookkey,dec=sys.argv[1:4]
    d=json.load(open(path,encoding='utf8')); D={int(k):v for k,v in json.load(open(dec,encoding='utf8')).items()}
    c=find(d,bookkey); n=0
    for i,(k,m) in reversed(list(enumerate(c))):
        a=D.get(i,'S')
        if a=='S': continue
        d[k]['text']=act(d[k]['text'],m,a); n+=1
    json.dump(d,open(path,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
    print(bookkey,'고친 곳',n,'/',len(c))
