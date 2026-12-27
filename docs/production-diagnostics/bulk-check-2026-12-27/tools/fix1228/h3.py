# 元の版が種2に全巻そろって在るのに、通常版に後の別の版が並んでいる頁を、機械で確かに分けられる物とそうでない物に分ける
import sqlite3,sys,collections,pickle,re,unicodedata,json,os
sys.path.insert(0,'.cache/bulk27'); import base as B
nz=B.nz; P=B.L('pages.pkl'); R=B.L('rk.pkl'); N=B.L('ndl.pkl')
c=sqlite3.connect('file:.cache/db-v2.sqlite?mode=ro',uri=True)
ed={}; by=collections.defaultdict(list); i2e={}; T={}
for sid,t,st in c.execute("select id,title,subtitle from series"): T[sid]=(t or '',st or '')
for eid,sid,ty,imp in c.execute("select id,series_id,type,imprint from editions"): ed[eid]=(sid,ty,imp)
for eid,n,i,d in c.execute("select edition_id,number,isbn13,release_date from volumes"):
    by[eid].append((n,i,str(d or '')))
    if i: i2e[i]=eid
s2e=collections.defaultdict(list)
for e,(s,ty,imp) in ed.items(): s2e[s].append(e)
O=json.load(open('data/seeds/edition-overrides.json',encoding='utf-8')); can={f[:-4] for f in os.listdir('data/seeds/edition-canonical')}
nf=lambda s:unicodedata.normalize('NFKC',s or '')
def bare(t):
    t=nf(t); t=re.sub(r'[（(\[【].*?[)）\]】]','',t); t=re.sub(r'(新装版|愛蔵版|完全版|復刻版|文庫版|ワイド版|新版|改訂版|デラックス版|豪華版)','',t); t=re.sub(r'(第?\s*\d+\s*巻?|上|中|下|vol\.?\s*\d+)\s*$','',t.strip(),flags=re.I); return nz(t)
pub=lambda i:B.pubcode(i) if hasattr(B,'pubcode') else i[4:8]
out=[]
for f,d in P.items():
    st=f[:-4]
    if not d['editions'] or st in can or d['slug'] in can or (O.get(d['slug']) or {}).get('editions'): continue
    e=d['editions'][0]
    if e['type']!='standard': continue
    V=[(v.get('number'),str(v.get('isbn13') or ''),str(v.get('release_date') or '')) for v in e['volumes']]
    if not V or not all(i for _,i,_ in V): continue
    shown={str(v.get('isbn13')) for x in d['editions'] for v in x['volumes']}
    main={n:(i,dt) for n,i,dt in V}; sids={ed[i2e[i]][0] for _,i,_ in V if i in i2e}
    best=None
    for s in sids:
        for eid in s2e[s]:
            _,ty,imp=ed[eid]
            if ty!='standard': continue
            by1=collections.defaultdict(list)
            for n,i,dt in by[eid]: by1[n].append((i,dt))
            hit=[n for n in main if n in by1 and any(i and i not in shown and dt[:4] and main[n][1][:4] and int(dt[:4])<=int(main[n][1][:4])-1 for i,dt in by1[n])]
            if len(hit)>=.5*len(main) and (best is None or len(hit)>best[0]): best=(len(hit),eid,s)
    if not best: continue
    k,eid,s=best; _,ty,imp=ed[eid]; X=by[eid]; nums=[n for n,i,dt in X]
    r=[]
    if len(set(nums))!=len(nums): r.append('元の版に同じ番号')
    if not all(i for _,i,_ in X): r.append('元の版に番号なし')
    if sorted(set(nums))!=list(range(1,max(nums)+1)): r.append('元の版が1からそろわない')
    if len(set(nums))!=len(main): r.append('巻数が違う')
    if sorted(main)!=list(range(1,len(main)+1)): r.append('今の版がそろわない')
    if k!=len(main): r.append('全部の巻で早くない')
    if nz(T[s][0])!=nz(d['title']) : r.append('題が違う')
    ta={bare(R[i][0]) for _,i,_ in X if i in R}; tb={bare(R[i][0]) for i,_ in main.values() if i in R}; 
    if ta and tb and not (ta&tb): r.append('楽天の題が違う')
    lab={nz(ed[i2e[i]][2]) for i,_ in main.values() if i in i2e}; 
    if len(lab)>1: r.append('今の版のレーベルが混ざる')
    out.append(dict(stem=st,slug=d['slug'],title=d['title'],now=e.get('imprint'),pub=e.get('publisher'),n=len(main),k=k,eid=eid,imp=imp,n0=len(set(nums)),why=r,first=X[0],cur=main.get(min(main)),lab=sorted(ed[i2e[i]][2] or '' for i,_ in main.values() if i in i2e)[:1],tabs=[(x['type'],x.get('label'),len(x['volumes'])) for x in d['editions'][1:]]))
pickle.dump(out,open('.cache/fix1228/h3.pkl','wb'))
print(len(out),'きれい',sum(not o['why'] for o in out),collections.Counter(w for o in out for w in o['why']))
