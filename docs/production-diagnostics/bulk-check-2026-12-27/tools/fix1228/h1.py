# 通常版の巻が「後の別の社の版」になっている頁を数える(種2に、もっと早い通常版の本が番号つきで在るのに出ていない)
import sqlite3,sys,collections,pickle
sys.path.insert(0,'.cache/bulk27'); import base as B
P=B.L('pages.pkl')
c=sqlite3.connect('file:.cache/db-v2.sqlite?mode=ro',uri=True)
ed={}; by=collections.defaultdict(list); sid_of={}; i2e={}
for eid,sid,ty,imp in c.execute("select id,series_id,type,imprint from editions"): ed[eid]=(sid,ty,imp)
for eid,n,i,d in c.execute("select edition_id,number,isbn13,release_date from volumes where isbn13 is not null"):
    by[eid].append((n,i,str(d or ''))); i2e[i]=eid
s2e=collections.defaultdict(list)
for e,(s,ty,imp) in ed.items(): s2e[s].append(e)
ov=set()
import json,os; O=json.load(open('data/seeds/edition-overrides.json',encoding='utf-8')); can={f[:-4] for f in os.listdir('data/seeds/edition-canonical')}
ex=set()
import re
for m in re.finditer(r'97[89]\d{10}',open('data/seeds/volume-exclude.yml',encoding='utf-8').read()): ex.add(m.group())
out=[]
for f,d in P.items():
    if not d['editions']: continue
    e=d['editions'][0]
    if e['type']!='standard': continue
    V=[(v.get('number'),str(v['isbn13']),str(v.get('release_date') or '')) for v in e['volumes'] if v.get('isbn13')]
    if not V: continue
    shown={str(v.get('isbn13')) for x in d['editions'] for v in x['volumes']}
    sids={ed[i2e[i]][0] for _,i,_ in V if i in i2e}
    main={n:(i,dt) for n,i,dt in V}
    best=None
    for s in sids:
        for eid in s2e[s]:
            _,ty,imp=ed[eid]
            if ty!='standard': continue
            hit=[(n,i,dt,main[n]) for n,i,dt in by[eid] if n in main and i not in shown and i not in ex and dt[:4] and main[n][1][:4] and int(dt[:4])<=int(main[n][1][:4])-2]
            if hit and (best is None or len(hit)>len(best[1])): best=(imp,hit)
    if best: out.append((len(best[1])/len(V),len(best[1]),len(V),f[:-4],d['title'],e.get('imprint'),e.get('publisher'),best[0],best[1][0],f[:-4] in can or d['slug'] in can,d['slug'] in O and bool(O[d['slug']].get('editions'))))
out.sort(reverse=True); pickle.dump(out,open('.cache/fix1228/h1.pkl','wb'))
print(len(out),'半分以上',sum(o[0]>=.5 for o in out)); 
for o in out[:90]: print(f"{o[1]}/{o[2]}",o[3][:34],o[4][:20],'|',o[5],'/',o[6],'| 早い版',o[7],o[8][1],o[8][2][:7],'今',o[8][3][0],o[8][3][1][:7],'canon' if o[9] else '','ovr' if o[10] else '')
