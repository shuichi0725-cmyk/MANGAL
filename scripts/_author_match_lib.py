# 全頁: 頁の著者が、その頁のISBNのNDL/楽天のどの表記にも出てこない人を数える(読むだけ)
import json,re,gzip,yaml,os,unicodedata,collections,sys
from concurrent.futures import ProcessPoolExecutor
D='data/manga.v2/'
def rd(fs):
    out=[]
    for f in fs:
        d=yaml.load(open(D+f,encoding='utf-8'),yaml.CSafeLoader)
        out.append((f[:-4],d['title'],[(a['name'],a.get('role'),'a') for a in d.get('authors') or []]+[(a['name'],a.get('role'),'o') for a in d.get('original_authors') or []],[str(v['isbn13']) for e in d['editions'] for v in e['volumes'] if v.get('isbn13')]))
    return out
kt=lambda s:''.join(chr(ord(c)+96) if 'ぁ'<=c<='ゖ' else c for c in s)
IT=str.maketrans("﨑髙德邊邉濵澤齋齊槇櫻嶋冨黑條眞彌遙瀨惠龍廣國實圓辻","崎高徳辺辺浜沢斎斉槙桜島富黒条真弥遥瀬恵竜広国実円辻")
nn=lambda s:kt(re.sub(r"[^\w]|_|・",'',re.sub(r',? ?(\d{4}-\d{0,4}|pub\. \d{4})','',unicodedata.normalize('NFKC',str(s or '')))).lower().translate(IT))
if __name__=='__main__':
    fs=[f for f in os.listdir(D) if f.endswith('.yml')]
    with ProcessPoolExecutor(8) as ex: pages=[p for c in ex.map(rd,[fs[i::32] for i in range(32)]) for p in c]
    want=collections.defaultdict(list)
    for n,p in enumerate(pages):
        for i in p[3]: want[i].append(n)
    rx=re.compile(r'97[89]\d{10}'); E=collections.defaultdict(collections.Counter); AU=collections.defaultdict(set)
    for l in gzip.open('.cache/ndl-dump/all.jsonl.gz','rt',encoding='utf-8'):
        i=l.find('"isbn"')
        for x in rx.findall(l[i:i+200]):
            if x in want:
                o=json.loads(l)
                for n in want[x]:
                    E[n]['N:'+' / '.join(o['dc_creator'])]+=1
                    AU[n]|={c['name'] for c in o['creators']}
    ra=re.compile(r'"author": ?"([^"]*)"')
    for l in open('.cache/rakuten-isbn-delta.jsonl',encoding='utf-8'):
        m=rx.search(l[:60])
        if m and m[0] in want:
            a=ra.search(l)
            if a and a[1]:
                for n in want[m[0]]: E[n]['楽:'+a[1]]+=1
    out=[]
    for n,(s,t,A,I) in enumerate(pages):
        if not any(k[2:].strip() for k in E[n]): continue
        ev=nn(' '.join(E[n])); au={nn(x) for x in AU[n]}
        bad=[(a,r,w,'統一名' if nn(a) in au else '根拠なし') for a,r,w in A if nn(a) and nn(a) not in ev]
        if bad: out.append({'src':s,'title':t,'n':len(I),'authors':A,'bad':bad,'ev':E[n].most_common(4),'auth':sorted(AU[n])[:12]})
    json.dump(out,open('.cache/auall.json','w',encoding='utf-8'),ensure_ascii=False)
    c=collections.Counter(b[3] for o in out for b in o['bad'])
    print('頁',len(pages),'証拠あり',sum(1 for n in range(len(pages)) if E[n]),'食い違い頁',len(out),c)
    print('根拠なしの人がいる頁',sum(any(b[3]=='根拠なし' for b in o['bad']) for o in out),'全員が根拠なし',sum(all(b[3]=='根拠なし' for b in o['bad']) and len(o['bad'])==len(o['authors']) for o in out))
