# 通常版の位置に特装版が入っている巻を数え直し、通常版の候補を手元の資料から探す(読むだけ)
import sys,json,re,pickle,unicodedata,collections,datetime
sys.path.insert(0,'.cache/bulk27'); import base as B
P=B.L('pages.pkl'); RK=B.L('rk.pkl'); T=json.load(open('.cache/isbn-title-map.json',encoding='utf-8')); H={}
for l in open('.cache/preorders/harvest-history.jsonl',encoding='utf-8'):
    if l.startswith('{'):
        try: o=json.loads(l)
        except Exception: continue
        if o.get('isbn') and o.get('title'): H[str(o['isbn'])]=o
print('頁',len(P),'楽天',len(RK),'題の表',len(T),'収集',len(H)); print(list(H.values())[0])
def title(i): return T.get(i) or (H.get(i) or {}).get('title') or (RK[i][0] if i in RK else '') or ''
SP=re.compile(r'特装|限定版|限定特|限定BOX|限定盤|限定セット|限定スタート|限定生産|初回限定|数量限定|付き?限|特別版|豪華版|同梱|プレミアム(?:エディション|版|BOX)|付プレミア|スペシャルエディション|サービスパック|(?<![A-Z])(?:DVD|CD|OVA|OAD|BD|Blu-?ray)(?:・[^付]{0,12})?(?:付|つき|BOX|セット)|(?:冊子|付録|グッズ|フィギュア|カード|カレンダー|ポスター|シール|ストラップ|キーホルダー|アクリル[^ ]{0,8}|クリアファイル|画集|BOX|ケース|ブック|本|集|帳|デッキ|グラス|チャーム|栞|しおり|バッグ|ポーチ|ドラマCD|特典)(?:付|つき)|初回(?!転)|限定(?=$|\s|】|\)|）)',re.I)
out=[]
for f,d in P.items():
    for ei,e in enumerate(d.get('editions') or []):
        for h in [e]+[x for x in e.get('versions') or [] if isinstance(x,dict)]:
            for v in h.get('volumes') or []:
                i=str(v.get('isbn13') or ''); t=title(i)
                if i and SP.search(unicodedata.normalize('NFKC',t)):
                    out.append(dict(stem=f[:-4],slug=d.get('slug'),title=d.get('title'),et=e.get('type'),el=e.get('label'),ver=h is not e,num=v.get('number'),isbn=i,date=str(v.get('release_date') or ''),t=t,cov=v.get('cover_url'),nvar=len(v.get('variants') or []),au=[a.get('name') for a in d.get('authors') or []]+[a.get('name') for a in d.get('original_authors') or []]))
print('特装版を名乗る主の巻',len(out),'頁',len({o['stem'] for o in out})); print(collections.Counter(o['et'] for o in out),'vers',sum(o['ver'] for o in out)); json.dump(out,open('.cache/fix1228/sp1.json','w',encoding='utf-8'),ensure_ascii=False)
