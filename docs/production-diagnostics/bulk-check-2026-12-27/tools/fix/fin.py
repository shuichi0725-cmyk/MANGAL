import pickle,json,io,re,collections,sys,os
sys.path.insert(0,'scripts'); import _kana_rules as KR,_author_keys as AK
N=pickle.load(open('.cache/fix1227/now.pkl','rb')); O={n:v[0] for n,v in json.load(io.open('.cache/fix1227/akeys-old.json',encoding='utf-8')).items()}; K=collections.defaultdict(set); tab=KR.yomi_table(); c=collections.Counter()
for f,p in N.items():
    for k in('authors','original_authors'):
        L=[a['name'] for a in p.get(k) or []]; c['同じ欄に2回']+=len(L)!=len(set(L)); 
        for a in p.get(k) or []:
            if a.get('romaji'): K[a['name']].add(AK.slug(a['romaji']))
            elif a.get('kana'): c['ローマ字なし']+=1
            else: c['よみなし']+=1
            c['書かれ方の違い']+=KR.tidy_author_name(a['name'])!=a['name']
            t=tab.get(re.sub(r'\s','',a['name'])); c['表と違う']+=bool(t and a.get('kana') and KR._cmp(t)!=KR._cmp(a['kana']))
    if not p.get('authors'): c['著者なし']+=1
G=collections.defaultdict(set); [G[re.sub(r'\s','',n)].add(n) for n in K]; R=collections.defaultdict(set); [R[next(iter(v))].add(n) for n,v in K.items()]
print(dict(c)); print('住所の在る人',len(K),'空白だけ違う組',sum(len(v)>1 for v in G.values()),'1人に2つ',sum(len(v)>1 for v in K.values()),'1つに2人',sum(len(v)>1 for v in R.values()),'動いた',sum(n in K and O[n] not in K[n] for n in O),'新しい人',sum(n not in O for n in K),'公開済みで今いない',sum(n not in K for n in O))
json.dump({n:next(iter(v)) for n,v in K.items()},io.open('.cache/fix1227/akeys-fin.json','w',encoding='utf-8'),ensure_ascii=False)
