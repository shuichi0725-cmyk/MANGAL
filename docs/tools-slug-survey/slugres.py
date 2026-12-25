import re,json,gzip,yaml
src=open('.cache/slugext.py',encoding='utf-8').read().split("base={}")[0]; exec(src)
O=json.load(open('.cache/slugall.json',encoding='utf-8')); C={o['slug'] for o in json.load(open('.cache/slugext.json',encoding='utf-8'))}
dic=yaml.safe_load(open('data/seeds/katakana-english.yml',encoding='utf-8'))
def vals(d):
    if isinstance(d,dict):
        for v in d.values(): yield from vals(v)
    elif isinstance(d,list):
        for v in d: yield from vals(v)
    elif isinstance(d,str): yield from d.lower().replace(' ','-').split('-')
EN=set(vals(dic))|set('nippon watashi watashitachi tokyo osaka love zoku of the and'.split())
W=[o for o in O if o[0] not in C]
PX=json.load(open('.cache/isbn-page-index.json',encoding='utf-8')); S={o[0] for o in W}; want={i:s for i,v in PX.items() for s in v if s in S}
nd={}; rx=re.compile(r'97[89]\d{10}')
for l in gzip.open('.cache/ndl-dump/all.jsonl.gz','rt',encoding='utf-8'):
    m=re.search(r'"isbn": \[([^\]]*)\]',l)
    if not m: continue
    h=[x for x in rx.findall(m[1]) if x in want]
    if h:
        for t in json.loads(l)['title']:
            if t.get('kana'): nd.setdefault(want[h[0]],re.sub(r'\s','',t['kana']))
out=[]
for s,t,k,q in W:
    N=nd.get(s) or ''; b=nz(rom(k)).replace('nihon','nipon').replace('watakushi','watashi').replace('tokyo','tokyo')
    bad=[w for w in s.split('-') if len(w)>1 and nz(w) not in b and w not in EN and not w.isdigit()]
    n2=nk(N).replace('nihon','nipon').replace('watakushi','watashi') if N else ''
    if not bad: continue
    if N and all(nz(w) in n2 for w in bad): st='頁の読み疑い'
    elif N and nk(N).startswith(nk(k)[:6]): st='slug疑い'
    else: st='裏なし'
    out.append((st,s,t,k,N,' '.join(bad)))
json.dump(out,open('.cache/slugres.json','w',encoding='utf-8'),ensure_ascii=False)
print(len(W),collections.Counter(o[0] for o in out))
for st in('頁の読み疑い','slug疑い'):
    print('##',st)
    for o in out:
        if o[0]==st: print(o[2][:22],'|',o[1][:44],'|',o[3][:22],'|',o[4][:22] if st[0]=='頁' else o[5][:40])
