import json,re
src=open('.cache/slugchk.py',encoding='utf-8').read().split("import difflib")[0]; exec(src)
R=json.load(open('.cache/slugres.json',encoding='utf-8'))
n2=lambda z:nz(z).replace('cch','tch').replace('yuu','iu').replace('yu','iu').replace('kocch','kotch')
SYL=re.compile(r"^(?:(?:[kgsztdnhbpmrw]|ky|gy|sh|j|ch|ts|ny|hy|by|py|my|ry|y|f)?[aiueo]|n(?![aiueoy])|([kstpgdbc])(?=\1|ch|sh|ts))+$")
A=[];B=[]
for st,s,t,k,N,bad in R:
    kk=n2(rom(k)); b=[w for w in bad.split() if n2(w) not in kk and SYL.match(w)]
    b=[w for w in b if not re.search(r'-'+w+r'(\d{4})?$','-'+s) or not re.search('[ぁ-ん一-龥]',t) or n2(s.replace('-'+w,''))!=kk]
    if not b: continue
    (B if re.search('[っッ]',t) and any(w.endswith('tsu') or w in('tsu','itsu','atsu') for w in b) else A).append((st,s,t,k,N,' '.join(b)))
print('漢字読み違い候補',len(A),'っ型',len(B))
for o in A: print(o[0][:2],o[2][:20],'|',o[1][:50],'|',o[3][:20],'|',o[4][:20] if o[0][0]=='頁' else '','|',o[5])
print('## っ'); print(' / '.join(o[2][:12]+'='+o[1][:26] for o in B))
json.dump([A,B],open('.cache/slugres2.json','w',encoding='utf-8'),ensure_ascii=False)
