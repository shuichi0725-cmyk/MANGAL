# Kindle「一部の巻だけ無い」型を手元の検索記録から埋める道具 手順4-check (2026-12-30)。 順番 = 2-gaps → 1-catalog → 3-match → 4-check。 出力は .cache/k31*.json k34.json。API は呼ばない
import json,sys,gzip,glob,re,collections as C
from concurrent.futures import ProcessPoolExecutor
from datetime import date
def scan(a):
    f,W=a;W=set(W);o={}
    sys.argv=['x']
    import importlib.util
    sp=importlib.util.spec_from_file_location('k','scripts/_kindle-asin-harvest.py');k=importlib.util.module_from_spec(sp);sp.loader.exec_module(k)
    R=re.compile(r'"asin": "([A-Z0-9]{10})"')
    for l in gzip.open(f,'rt',encoding='utf-8'):
        hit={x for x in R.findall(l)}&W-set(o)
        if not hit:continue
        for x in ((json.loads(l).get('resp')or{}).get('searchResult')or{}).get('items')or[]:
            if x.get('asin') in hit:
                b=k._item_brief(x);o[b['asin']]=[bool(k._not_manga(b['nodes'])),bool(k._is_color_ed(b['title'])),b['binding'],b['nodes'][:6]]
    return o
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    O=json.load(open('.cache/k34.json',encoding='utf-8'));ok=[o for o in O if o['w'].strip() in('T1日付','T2同じ表記の続き','T3版が1つ','T4全巻そろい')]
    W=[o['res']['a'] for o in ok];N={}
    with ProcessPoolExecutor(2) as ex:
        for r in ex.map(scan,[(f,W) for f in glob.glob('.cache/kindle-asin/raw/*.jsonl.gz')]):
            for a,v in r.items():N.setdefault(a,v)
    json.dump(N,open('.cache/k35-nodes.json','w',encoding='utf-8'),ensure_ascii=False)
    print('選んだ',len(W),'重複',len(W)-len(set(W)),'分類あり',len(N))
    def show(t,l):
        G=C.defaultdict(list)
        for o in l:G[o['src'],o['edition']].append(o)
        print('##',t,len(l),len(G))
        for g in G.values():
            o=g[0];h=o['res'];print(' ',o['title'][:20],'|',o['edition'][:8],o['h'],'/',o['n'],'|',','.join(str(x['number']) for x in g)[:16],'|',o['our_date'],'|',h['z'][:70],h['dt'],o['w'][:2])
    show('小説・カラー',[o for o in ok if N.get(o['res']['a'],[0,0])[0] or N.get(o['res']['a'],[0,0])[1]])
    show('T1で番号なし・副題あり',[o for o in ok if o['w'][:2]=='T1' and (o['res']['n']==0 or o['res']['sub'] and o['h']<=1)][:70])
    show('T2で証拠が薄い',[o for o in ok if o['w'][:2]=='T2' and o['h']<=1 and o['n']-o['h']>=2])
    show('T2で副題',[o for o in ok if o['w'][:2]=='T2' and o['h']>1 and o['res']['sub']])
