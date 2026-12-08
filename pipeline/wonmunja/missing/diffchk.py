import json,sys,re,difflib
b=sys.argv[1]
CFG={'mb':'민사법','mc':'민사법','a':'형사법','b':'형사법','c':'형사법','pa':'공법'}
import subprocess
P=f'data/{CFG[b]}/casebook_cases.json'
O=json.loads(subprocess.run(['git','-C','/home/user/CASE_Practice','show','HEAD:'+P],capture_output=True).stdout)
N=json.load(open('/home/user/CASE_Practice/'+P))
for k in N:
    if re.match(r'[a-z]+',k).group()!=b or O[k]['text']==N[k]['text']: continue
    a,c=O[k]['text'],N[k]['text']
    for op,i1,i2,j1,j2 in difflib.SequenceMatcher(None,a,c,autojunk=False).get_opcodes():
        if op!='equal': print(k,op,repr(a[max(0,i1-8):i2+8]),'->',repr(c[max(0,j1-8):j2+8]))
