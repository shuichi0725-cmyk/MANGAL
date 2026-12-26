from chk import *
from chk5 import split
A=alias(); RAW=json.load(open('../madb-isbn-creators-raw.json',encoding='utf-8')); o=[]; part=[]
for f,d in P.items():
    au=d.get('authors') or []; oa=d.get('original_authors') or []; S=collections.Counter(); K=set(); n=0; hoka=False; both=0; ex=''
    for ei,e,v in vols(d):
        i=str(v.get('isbn13') or ''); r=RK.get(i); q=ND.get(i)
        if not(r and r[5]) and not(q and q[6]): continue
        n+=1; s=set()
        if r:
            s|=rknames(r); K|={kn(x) for x in re.split('[/／,、]',r[6]) if kn(x)}; hoka|=bool(re.search('他|ほか|編集部|アンソロ',r[5]))
        if q: s|=ndlnames(q)|{man(z) for x in q[6] for z,_ in split(x)}; K|={kn(''.join(k.split(',')[:2])) for x,k in q[5]}; hoka|=bool(re.search('ほか|他',' '.join(q[6]))); ex=ex or ' ; '.join(q[6])
        elif r: ex=ex or r[5]
        for x in s: S[x]+=1
    if not n: continue
    def hit(a):
        s={man(a['name'])}|A.get(man(a['name']),set()); k=kn(re.sub('マンガカ$','',a.get('kana') or ''))
        return max([S[y] for y in S for x in s if x and (x==y or (len(x)>1 and len(y)>1 and (x in y or y in x)))] or [0]) or (n if len(k)>2 and k in K else 0)
    H=[hit(a) for a in au]; HO=[hit(a) for a in oa]
    ra=any('=' in x for x in ()) 
    if au and not any(H): o.append((d['slug'],d['title'],'・'.join(a['name'] for a in au),'・'.join(a['name'] for a in oa),ex[:90],n,'原作欄に本人' if any(HO) else '頁に本人なし','ほか' if hoka else '',sum(1 for _ in vols(d))))
    elif au and not hoka and any(h==0 for h in H+HO): part.append((d['slug'],d['title'],'・'.join(a['name'] for a,h in zip(au+oa,H+HO) if h==0),'・'.join(a['name'] for a in au)+' 原:'+'・'.join(a['name'] for a in oa),ex[:90],n))
w('作者_著者欄が全員ちがう',o,['slug','題','著者欄','原作欄','資料','巻','型','ほか','頁の巻']); w('作者_一部がちがう',part,['slug','題','資料にいない人','頁の作者','資料','巻'])
print(collections.Counter((r[6],r[7]) for r in o))
