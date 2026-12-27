import io,collections,json,gzip,pickle,sys
sys.path.insert(0,'.cache/bulk27'); import base as B
L=[l.split('\t') for l in io.open('docs/production-diagnostics/bulk-check-2026-12-27/b5-別の作品の情報(AniList).tsv',encoding='utf-8').read().splitlines()]
R=[dict(slug=x[0],title=x[1],au=x[2],yr=x[3],al=int(x[4]),alt=x[5],ala=x[6],aly=x[7],why=x[8],gap=x[9],prev=x[10],form=x[11],en=x[12] if len(x)>12 else '') for x in L[1:]]
ids={r['al'] for r in R}; A={}
with gzip.open('.cache/anilist-manga-dump-v3.jsonl.gz','rt',encoding='utf-8') as f:
    for l in f:
        o=json.loads(l)
        if o['id'] in ids: A[o['id']]=o
print(len(ids),len(A)); o=A[R[5]['al']]; print({k:(str(v)[:160]) for k,v in o.items() if k not in('tags','relations','description')})
P=B.L('pages.pkl'); by={d.get('slug'):f for f,d in P.items()}
gone=[r['slug'] for r in R if r['slug'] not in by]; print('頁が無い',len(gone),gone[:8])
cur=0; ch=[]
for r in R:
    f=by.get(r['slug']); 
    if not f: continue
    r['stem']=f[:-4]; d=P[f]; r['pid']=(d.get('ids') or {}).get('anilist') or d.get('anilist_id') or (d.get('external_ids') or {}).get('anilist'); cur+=str(r['pid'])==str(r['al'])
print('今も結び付いている',cur,'頁のキー',[k for k in P[by[R[5]['slug']]]]); pickle.dump((R,A),open('.cache/fix1228/al1.pkl','wb'))
