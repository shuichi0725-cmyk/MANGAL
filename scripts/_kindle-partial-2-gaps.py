# Kindle「一部の巻だけ無い」型を手元の検索記録から埋める道具 手順2-gaps (2026-12-30)。 順番 = 2-gaps → 1-catalog → 3-match → 4-check。 出力は .cache/k31*.json k34.json。API は呼ばない
import json,sys,collections as C,random
sys.stdout.reconfigure(encoding='utf-8')
H='.cache/kindle-asin/harvest/'
rd=lambda p:[json.loads(l) for l in open(p,encoding='utf-8') if l.strip()]
seed={r['isbn13'] for r in rd('data/seeds/kindle-asin.jsonl')}
idx={r[0]:r for r in json.load(open('data/manga-list-index.json',encoding='utf-8'))['d']}
done=set(open(H+'gap-done.txt',encoding='utf-8').read().splitlines())
tg={(t['src'],t['number']) for t in rd(H+'gap-targets.jsonl') if t['key'] not in done}
res=C.defaultdict(list)
for g in rd(H+'gap-results.jsonl'):
    if g['mode']=='vol':res[(g['src'],g['number'])].append(g['result'])
rev={r['isbn'] for r in rd('data/seeds/kindle-asin-review.jsonl')}
by=C.defaultdict(list)
for r in rd(H+'candidates-v2.jsonl'):by[(r['src'],r['edition'])].append(r)
TD='2026-12-30';pg=C.defaultdict(set)
for (s,_),vs in by.items():
    for r in vs:
        if r['isbn13'] in seed:pg[s].add(r['number'])
out=[]
for (s,e),vs in by.items():
    vs=[r for r in vs if r['number'] is not None and r['our_date'] and r['our_date']<=TD[:len(r['our_date'])]]
    if len(vs)<2:continue
    have=[r['number'] for r in vs if r['isbn13'] in seed]
    if not have:continue
    top=max(r['number'] for r in vs)
    for r in vs:
        if r['isbn13'] in seed or r['number'] in have:continue
        out.append(dict(r,last=r['number']==top,other=r['number'] in pg[s],mid=min(have)<r['number']<max(have),n=len(vs),h=len(have),
          q='対象' if (s,r['number']) in tg else '引いた' if any(x in('none','hit','hit_neighbor') for x in res.get((s,r['number']),[])) else '打ち切り' if res.get((s,r['number'])) else '巻番号では未照会',rv=r['isbn13'] in rev))
def S(n,l):print(n,len(l),'巻',len({r['src'] for r in l}),'作品')
S('版の一部だけ無い 全部',out);S(' 最終巻だけ',[r for r in out if r['last']])
M=[r for r in out if not r['last']];S(' 最終巻以外',M);S('  うち別の版で同じ番号は付いている',[r for r in M if r['other']])
X=[r for r in M if not r['other']];S('  ★どの版にも無い',X);S('   間の巻',[r for r in X if r['mid']])
print('判定',C.Counter(r['verdict']+':'+(r['why'] or '') for r in X).most_common(20))
print('照会',C.Counter((r['verdict'],r['q']) for r in X).most_common());print('見直し済み',sum(r['rv'] for r in X))
g=C.defaultdict(list)
for r in X:g[(r['src'],r['edition'])].append(r)
print('抜けの割合: 半分以上付いている版',sum(1 for l in g.values() if l[0]['h']*2>=l[0]['n']),'巻',sum(len(l) for l in g.values() if l[0]['h']*2>=l[0]['n']),'/ 1冊抜け',sum(len(l)==1 for l in g.values()),'2〜5',sum(2<=len(l)<=5 for l in g.values()),'6以上',sum(len(l)>5 for l in g.values()))
json.dump(X,open('.cache/k31.json','w',encoding='utf-8'),ensure_ascii=False)
def show(l,k):
    random.seed(4)
    for x in random.sample(l,min(k,len(l))):
        a=x[0];print(' ',(idx.get(a['slug']) or [0,a['slug']])[1][:28],'|',a['edition'][:18],a['h'],'/',a['n'],'| 抜け',','.join(str(r['number']) for r in x)[:50],'|',a['verdict'],a['why'],a['q'],'|',(a.get('kindle_title')or'')[:45],a.get('kindle_date') or '',a['our_date'])
for vd in('none','review'):
    print('##',vd);show([l for l in g.values() if l[0]['verdict']==vd],22)
print('## 抜けの多い順');show(sorted(g.values(),key=lambda l:-len(l))[:15],15)
