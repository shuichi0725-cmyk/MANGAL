import sys,json,csv,collections,re,yaml,io,glob
sys.path.insert(0,'.cache/bulk27'); sys.path.insert(0,'scripts'); import base as B
P=B.L('pages.pkl'); R=B.L('rk.pkl'); L=getattr(yaml,'CSafeLoader',yaml.SafeLoader)
S={d['slug']:f for f,d in P.items()}; print('頁',len(P))
main={}; var={}
for f,d in P.items():
    for e in d['editions']:
        for v in e['volumes']:
            if v.get('isbn13'): main.setdefault(str(v['isbn13']),[]).append((f[:-4],e.get('label'),v.get('number'),v))
            for x in v.get('variants') or []:
                if x.get('isbn13'): var.setdefault(str(x['isbn13']),[]).append((f[:-4],v.get('number')))
# A
sp=[]
for l in open('data/seeds/special-edition-fix-changelog.jsonl',encoding='utf-8'):
    d=json.loads(l)
    if str(d.get('at') or '')[:10]=='2026-12-28' and d.get('op') in('seed-add','seed-cover-fill'): sp.append((d.get('slug'),str(d.get('special_isbn')),str(d.get('normal_isbn') or d.get('after'))))
bad=[x for x in sp if x[1] in main or x[2] not in main]; print('A 入れ替え',len(sp),'まだ特装版が主',len(bad),bad[:6])
pat=re.compile('特装|限定|初回|豪華版|付録|付き|つき|同梱|小冊子')
left=[(i,m[0][:3],R[i][0],R[i][2]) for i,m in main.items() if i in R and re.search('特装|限定|初回|同梱|付き|プレミアム',(R[i][0] or '')+(R[i][2] or ''))]
import pickle
left=[(i,m[0][:3],R[i][0],R[i][2],R[i][3]) for i,m in main.items() if i in R and re.search('特装版|限定版|初回限定|同梱版|付き特装|小冊子付',(R[i][0] or '')+(R[i][2] or ''))]
pickle.dump(left,open('.cache/fix1228/left_sp.pkl','wb')); print('主の巻が特装版・限定版を名乗る残り',len(left)); cc=collections.Counter(x[1][0] for x in left); print(cc.most_common(25))

# B
old=[r for r in csv.reader(open('data/seeds/author-name-variants.tsv',encoding='utf-8'),delimiter='\t') if r and not r[0].startswith('#')]
on={r[0] for r in old if len(r)>1 and r[0]!=r[1]}
c=collections.Counter(a['name'] for d in P.values() for a in (d['authors']+(d.get('original_authors') or [])) if a['name'] in on); print('B 前の書き方が残る',len(c),c.most_common(6))
# 2a
dr=ng=0; ngl=[]
for l in open('data/seeds/anilist-link-changelog.jsonl',encoding='utf-8'):
    d=json.loads(l)
    if d.get('at')!='2026-12-28': continue
    f=S.get(d['slug'])
    if not f: continue
    dr+=1; now=P[f].get('anilist_id')
    if now!=d.get('after'): ng+=1; ngl.append((d['slug'],d['before'],d['after'],now))
print('2a 直した結び',dr,'合わない',ng,ngl[:8])
