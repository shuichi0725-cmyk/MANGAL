"""途中巻の保留(requeue_hold の ex_mid=1巻が手元に無い)を、楽天の題検索1回ずつで全巻そろうか調べる(読むだけ・再開可)。
使い方: python scripts/_preorder-hold-recover.py   (約1.3秒/件・200件で約5分 → run_in_background)
入力: .cache/preorders/classified.json / 出力: .cache/preorders/hold-recover.jsonl(1行1保留・hits=楽天の応答。紹介文・書影・ヨミ込み)
既に頁に載っているISBNは飛ばす(先に _exists.py --build)。429が4件続いたら中断。
結果の使い方は skill daily-distill「2026-12-24 の恒久修正」5。"""
import json,sys,os,re
if '-h' in sys.argv or '--help' in sys.argv: print(__doc__); sys.exit(0)
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')); sys.path.insert(0,'scripts')
from _lookup import rakuten_live_retry,_env
d=json.load(open('.cache/preorders/classified.json',encoding='utf-8'))
idx=json.load(open('.cache/isbn-page-index.json',encoding='utf-8'))
R=[r for r in d['requeue_hold'] if 'ex_mid' in (r.get('reason') or '')]
O='.cache/preorders/hold-recover.jsonl'; done={json.loads(l)['isbn'] for l in open(O,encoding='utf-8')} if os.path.exists(O) else set()
print(len(R),'索引に既在',[r['isbn'] for r in R if r['isbn'] in idx],flush=True)
e=_env(); f=open(O,'a',encoding='utf-8'); bad=0
from _preorder_title_lib import split_title
for r in R:
    if r['isbn'] in done or r['isbn'] in idx: continue
    b=split_title(r['title']).get('base') or r['title']
    q=re.split(r'[〜~＜<【(（\-ー]{1}\s*(?=\S{6,})',b)[0].strip() if len(b)>25 else b
    q=q if len(q)>=3 else b
    try: x=rakuten_live_retry(e,title=q[:40]); bad=0
    except Exception as ex:
        bad+=1; print('ERR',r['isbn'],str(ex)[:80],flush=True)
        if bad>=4: print('連続失敗=中断'); sys.exit(2)
        continue
    x=x if isinstance(x,list) else x.get('Items',[])
    f.write(json.dumps({'isbn':r['isbn'],'title':r['title'],'vol':r.get('_vol'),'base':r.get('_base'),'q':q,'author':r.get('author'),'pub':r.get('publisher'),'series':r.get('seriesName'),'date':r.get('salesDate'),'hits':[{k:(i.get('Item',i)).get(k) for k in('isbn','title','titleKana','author','authorKana','publisherName','salesDate','seriesName','booksGenreId','itemCaption','largeImageUrl')} for i in x]},ensure_ascii=False)+'\n'); f.flush()
print('done')
