# Kindle「一部の巻だけ無い」型を手元の検索記録から埋める道具 手順3-match (2026-12-30)。 順番 = 2-gaps → 1-catalog → 3-match → 4-check。 出力は .cache/k31*.json k34.json。API は呼ばない
import json,sys,re,collections as C,unicodedata as U
from datetime import date
sys.stdout.reconfigure(encoding='utf-8')
rd=lambda p:[json.loads(l) for l in open(p,encoding='utf-8') if l.strip()]
nm=lambda s:re.sub(r'[^\w]|_|ー','',U.normalize('NFKC',s or '')).lower().replace('髙','高').replace('﨑','崎')
al=json.load(open('.cache/k31-cat.json',encoding='utf-8'));X=json.load(open('.cache/k31.json',encoding='utf-8'))
idx={r[0]:r for r in json.load(open('data/manga-list-index.json',encoding='utf-8'))['d']}
seed={r['isbn13']:r for r in rd('data/seeds/kindle-asin.jsonl')};used={r['kindle_asin']:i for i,r in seed.items()}
rev={r['isbn'] for r in rd('data/seeds/kindle-asin-review.jsonl')}
BAD=re.compile(r'単話|話売|分冊|合冊|合本|無料|試し|プチ(?!ル)|マイクロ|雑誌掲載|第?\d+話|期間限定|小説|ノベル|文庫J|ガイド|ファンブック|セット|番外|外伝|スピンオフ|特別編|学習まんが|歴史まんが|アニメコミック|フィルムコミック|傑作選|画集|ジュニア文庫|BOX|総集編|セレクション|EPISODE|story\d|#\d|act\.?\d|Part ?\d|英語|English|連載版|MFブックス|BOOKS|GAノベル|スニーカー文庫|電撃文庫|オーバーラップ文庫|HJ文庫|ファンタジア文庫|ヒーロー文庫|ツギクルブックス|レジーナ|BKブックス|Mブックス|TOブックス|サーガフォレスト|ガガガ文庫|GA文庫|ダッシュエックス文庫|講談社ラノベ|富士見L|ビーズログ文庫|ビーンズ文庫|オレンジ文庫|メディアワークス文庫',re.I)
COL=re.compile(r'カラー版|フルカラー|セミカラー|カラーコミック')
RE_ED=re.compile(r'新装版|完全版|愛蔵版|文庫|ワイド|復刻|極!単行本|DX版|デラックス|リマスター|新版|改訂|増補')
KJ={'一':1,'二':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10,'壱':1,'弐':2,'参':3,'上':1,'下':2}
def d(s):
    p=[int(x) for x in(s or'').split('-') if x.isdigit()]
    return date(p[0],p[1] if len(p)>1 else 6,p[2] if len(p)>2 else 15) if p else None
def label(z):
    m=re.findall(r'[\(（]([^()（）]*)[\)）]',z);return nm(m[-1]) if m and not re.fullmatch(r'\s*\d+\s*',m[-1]) else ''
def parse(z,n):
    j=c=0
    while c<len(n) and j<len(z):c+=len(nm(z[j]));j+=1
    while j<len(z) and z[j] in 'ー-!！?？。~〜…♥♡☆★♪':j+=1
    rest=z[j:]
    r=re.sub(r'【[^】]*】|\[[^\]]*\]|〔[^〕]*〕|<[^>]*>',' ',rest)
    r=re.sub(r'\([^()]*[^\d()\s][^()]*\)',' ',r).strip()
    m=re.match(r'^[\s:・.\-~〜]*(?:第|vol\.?|volume)?\s*\(?\s*(\d{1,3})(?![\d.])\s*\)?\s*(巻|集)?(.*)$',r,re.I)
    if m:
        if re.match(r'\s*(部|章|編|幕|期|年|弾|シーズン|歳|人|つ|th|号|周年|時|日|月|版)',m[3]):return None
        return int(m[1]),'',m[3].strip()
    m=re.match(r'^\s*\(?([一二三四五六七八九十壱弐参上下])\)?\s*巻?(?=\s|$)(.*)$',r)
    if m:return KJ[m[1]],'',m[2].strip()
    if not re.search(r'\w',r):return 0,'',''   # 番号なし
    m=re.match(r'^(.*?)[\s:(~〜\-]+(?:第|vol\.?)?(\d{1,3})\s*\)?\s*(?:巻|集)?(.*)$',r,re.I) or re.match(r'^(.*?\D)(\d{1,3})\s*\)?\s*(?:巻|集)?(\W.*)?$',r)
    if m:
        if re.match(r'\s*(部|章|幕|期|年|弾|シーズン|歳|人|号|周年|時|日|月)',m[3] or '') or re.search(r'第\s*$|第\d+部',m[1]):return None
        return int(m[2]),nm(m[1]),(m[3] or '').strip()
    return None
bp=C.defaultdict(list)
for a,(t,dt,au) in al.items():
    z=U.normalize('NFKC',t)
    if BAD.search(z) or COL.search(z):continue
    bp[nm(z)[:2]].append((z,nm(z),dt[:10],[nm(x) for x in au if x],a))
edv=C.defaultdict(list)
S={x['src'] for x in X}
for r in (json.loads(l) for l in open('.cache/kindle-asin/harvest/candidates-v2.jsonl',encoding='utf-8')):
    if r['src'] in S:edv[r['src'],r['edition']].append(r)
ned=C.Counter(s for s,_ in edv)
memo={}
def items(slug):
    if slug in memo:return memo[slug]
    ix=idx.get(slug);h=[]
    if ix:
        t=U.normalize('NFKC',ix[1]);au=[nm(a.split('\t')[0]) for a in (ix[8]or[])+(ix[9]or[])]
        t2=re.sub(r'\([^)]*\)|【[^】]*】|〔[^〕]*〕','',t).strip()
        seen=set()
        for T in(t,t2):
            n=nm(T)
            if not n:continue
            for z,zn,dt,ka,a in bp.get(n[:2],[]):
                if a in seen or not zn.startswith(n):continue
                am=any(x and y and(x in y or y in x) for x in au for y in ka)
                if au and ka and not am:continue
                q=parse(z,n)
                if q:seen.add(a);h.append(dict(a=a,z=z,dt=dt,n=q[0],sub=q[1],lab=label(z),am=am,ed=bool(RE_ED.search(z))))
    memo[slug]=h;return h
out=[];why=C.Counter()
for r in X:
    H=items(r['slug']);vs=edv[r['src'],r['edition']];od=d(r['our_date']);sibs=[used_a for v in vs if v['isbn13'] in seed for used_a in[seed[v['isbn13']]['kindle_asin']]]
    ha={h['a']:h for h in H};SB=C.Counter((ha[a]['sub'],ha[a]['ed']) for a in sibs if a in ha);SL=C.Counter(ha[a]['lab'] for a in sibs if a in ha);GA=C.Counter((ha[s['kindle_asin']]['sub'],ha[s['kindle_asin']]['ed'],ha[s['kindle_asin']]['lab']) for v in vs if v['isbn13'] in seed for s in[seed[v['isbn13']]] if s['kindle_asin'] in ha and s.get('grade')=='A')
    top=max(v['number'] for v in vs)
    c=[h for h in H if (h['n']==r['number'] or(h['n']==0 and r['number']==1)) and h['a'] not in used]
    res=None;w=''
    if r['isbn13'] in rev:w='前に見直し済み'
    elif not c:w='手元に合う物なし'
    else:
        dd=lambda h:abs((d(h['dt'])-od).days) if d(h['dt']) and od else 99999
        c.sort(key=lambda h:(dd(h)>62,-SB[h['sub'],h['ed']],-SL[h['lab']],h['n']==0,dd(h)))
        def tier(h):
            if od and len(r['our_date'])>=10 and dd(h)<=3 and '特装' not in h['z']:return 'T1日付'
            if '特装' in h['z'] and '電子特装' not in h['z']:return None
            if d(h['dt']) and od and (od-d(h['dt'])).days>120:return None
            if '豪華版' in h['z']:return None
            if h['ed'] and '極!単行本' not in h['z'] and not RE_ED.search(r['edition']) and not SB[h['sub'],True]:return None
            if RE_ED.search(r['edition']) and not h['ed'] and not SB[h['sub'],False]:return None
            if dd(h)<=62:return 'T1日付'
            run=[x for x in H if x['sub']==h['sub'] and x['ed']==h['ed'] and x['lab']==h['lab'] and x['n']]
            mx=max((x['n'] for x in run),default=0);k3=(h['sub'],h['ed'],h['lab'])
            if SB[h['sub'],h['ed']] and SL[h['lab']]>0 and (h['am'] or h['lab']) and mx<=top+1 and (GA[k3] or mx==top):return 'T2同じ表記の続き'
            R2=[x for x in H if x['sub']==h['sub'] and x['lab']==h['lab'] and x['n'] and x['ed']==h['ed']]
            if h['am'] and top>=3 and not re.search('完全版|新装版|愛蔵|文庫|ワイド|豪華',h['z']) and max((x['n'] for x in R2),default=0)==top and len({x['n'] for x in R2})>=0.8*top and not RE_ED.search(r['edition']) and (not h['sub'] or SB[h['sub'],h['ed']]):return 'T4全巻そろい'
            if not h['sub'] and ned[r['src']]==1 and run and max(x['n'] for x in run)<=top and len({x['n'] for x in run})>=min(3,top-1):return 'T3版が1つ'
            return None
        c2=[(tier(h),h) for h in c];ok=[(t,h) for t,h in c2 if t]
        if not ok:w='別の版・別の編の疑い';res=c[0]
        else:
            o={'T':0};ok.sort(key=lambda x:x[0]);t,h=ok[0]
            same=[x for u,x in ok if u==t and x is not h]
            amb=[x for x in same if (x['sub'],x['ed'],x['lab'])==(h['sub'],h['ed'],h['lab']) and abs(dd(x)-dd(h))<=3] if t[:2]!='T1' else [x for x in same if x['sub']==h['sub'] and x['ed']==h['ed']]
            if amb:
                al_=[h]+amb;c3=[x for x in al_ if not re.search('特装|特別版|小冊子|豪華|BOOK付|パンフ|初回限定',x['z'])]
                if len(c3)>1:
                    c4=[x for x in c3 if '単行本版' in x['z']]
                    m0=min(dd(x) for x in c3);c5=[x for x in c3 if dd(x)==m0]
                    c3=c4 if len(c4)==1 else c5 if len(c5)==1 and t[:2]=='T1' else [x for x in c3 if '【' not in x['z']]
                if len(c3)==1:h=c3[0];amb=[]
            res=h;w=t+('+同じ題が複数' if amb else '')
            if amb:r=dict(r,amb=[(x['a'],x['z'][:60],x['dt']) for x in [h]+amb])
    why[w]+=1;out.append(dict(r,w=w,res=res,title=(idx.get(r['slug'])or[0,''])[1]))
# 同じASINを2巻に使わない
cnt=C.Counter(o['res']['a'] for o in out if o['w'][:1]=='T')
grp=C.defaultdict(set)
for o in out:
    if o['w'][:1]=='T' and cnt[o['res']['a']]>1:grp[o['res']['a']].add((o['h'],o['edition']))
for o in out:
    g=grp.get(o['res']['a']) if o['res'] else None
    if o['w'][:1]=='T' and g and len(g)>1:
        b=sorted(g,reverse=True)
        if b[0][0]>=3*b[1][0] and o['edition']==b[0][1]:cnt[o['res']['a']]=1;o['w']+=' '
        elif b[0][0]>=3*b[1][0]:o['w']='ほかの版が使う'
for o in out:
    if o['w'][:1]=='T' and cnt[o['res']['a']]>1:o['w']='同じASINが2巻に当たる'
for k,n in C.Counter(o['w'] for o in out).most_common():print(k,n,'巻',len({o['src'] for o in out if o['w']==k}),'作品')
json.dump(out,open('.cache/k34.json','w',encoding='utf-8'),ensure_ascii=False)
import random;random.seed(int(sys.argv[1]) if len(sys.argv)>1 else 1)
for k in sorted({o['w'] for o in out}):
    if k in('手元に合う物なし','前に見直し済み'):continue
    G=C.defaultdict(list)
    for o in out:
        if o['w']==k:G[o['src'],o['edition']].append(o)
    print('##',k)
    for l in random.sample(list(G.values()),min(18,len(G))):
        o=l[0];h=o['res'];print('  ',o['title'][:22],'|',o['edition'][:12],o['h'],'/',o['n'],'|',','.join(str(x['number']) for x in l)[:24],'|',o['our_date'],'|',h['z'][:62],h['dt'],h['a'],'|',[x for x in o.get('amb',[])][1:3])
