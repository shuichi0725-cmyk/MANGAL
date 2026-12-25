import json,re,sys,io,contextlib
import difflib
src=open('.cache/slugchk.py',encoding='utf-8').read().split("import difflib")[0]; exec(src)
L={r['public_slug'] for r in csv.DictReader(open('docs/production-diagnostics/slug-dict-bug-pages.tsv',encoding='utf-8'),delimiter='\t')}
n=0;out=[]
for s,r in I.items():
    t=r['title']; k=r['title_kana'] or ''
    if s in L or not k or re.search('[ァ-ヶA-Za-zＡ-Ｚａ-ｚ0-9０-９一二三四五六七八九十百千万]',t) or re.search('[A-Za-z0-9]',k): continue
    n+=1; b=rom(k); x=nz(s); y=nz(b)
    if x==y: continue
    m=re.sub(r'-(?:[a-z]+)?(?:19|20)\d\d$|-[a-z]+$','',s)
    if nz(m)==y or y.startswith(nz(m)) or x.startswith(y): continue
    out.append((s,t,k,round(difflib.SequenceMatcher(None,x,y).ratio(),2)))
import collections
print('対象',n,'不一致',len(out)); json.dump(out,open('.cache/slugall.json','w',encoding='utf-8'),ensure_ascii=False)
import random; random.seed(1)
for o in random.sample(out,min(70,len(out))): print(*o,sep=' | ')
