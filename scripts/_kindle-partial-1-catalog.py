# Kindle「一部の巻だけ無い」型を手元の検索記録から埋める道具 手順1-catalog (2026-12-30)。 順番 = 2-gaps → 1-catalog → 3-match → 4-check。 出力は .cache/k31*.json k34.json。API は呼ばない
import json,sys,gzip,glob,re,collections as C,unicodedata as U
from concurrent.futures import ProcessPoolExecutor
def nf(s):return re.sub(r'\s','',U.normalize('NFKC',s or '')).lower()
def one(f):
    o={}
    for l in gzip.open(f,'rt',encoding='utf-8'):
        if '"status": 200' not in l[:3000] or '"asin"' not in l:continue
        try:its=((json.loads(l).get('resp')or{}).get('searchResult')or{}).get('items')or[]
        except Exception:continue
        for x in its:
            a=x.get('asin')
            if a in o:continue
            i=x.get('itemInfo')or{};b=i.get('byLineInfo')or{}
            o[a]=[(i.get('title')or{}).get('displayValue')or'',((i.get('productInfo')or{}).get('releaseDate')or{}).get('displayValue')or((i.get('contentInfo')or{}).get('publicationDate')or{}).get('displayValue')or'',[c.get('name')for c in b.get('contributors')or[]]]
    return o
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    fs=sorted(glob.glob('.cache/kindle-asin/raw/*.jsonl.gz'));al={}
    with ProcessPoolExecutor(4) as ex:
        for o in ex.map(one,fs):al.update(o)
    json.dump(al,open('.cache/k31-cat.json','w',encoding='utf-8'),ensure_ascii=False);print(len(fs),'files',len(al))
    for k in('めしばな刑事タチバナ','名探偵コナン7','馬なり1ハロン劇場','dr.コトー診療所','ケロロ軍曹(','神さまの怨結び','百と卍','雷神とリーマン','イマジン'):
        m=sorted((t[0][:60],t[1][:10],a) for a,t in al.items() if nf(k) in nf(t[0]))
        print('==',k,len(m));[print('  ',*x) for x in m[:14]]
