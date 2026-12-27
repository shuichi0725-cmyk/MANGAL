# レーベルの直しの最終表を作る(書くのは g9.pkl だけ)
import sys,collections,pickle,re,unicodedata
sys.path.insert(0,'.cache/bulk27'); import base as B
nz=B.nz; P=B.L('pages.pkl'); LB,co,cnt,use=pickle.load(open('.cache/fix1228/g4.pkl','rb')); O=pickle.load(open('.cache/fix1228/g6.pkl','rb')); G5=pickle.load(open('.cache/fix1228/g5.pkl','rb')); G2=pickle.load(open('.cache/fix1228/g2.pkl','rb')); inT={(o['stem'],o['ei']) for o in G2}
nf=lambda s:unicodedata.normalize('NFKC',s or '').strip()
raw=collections.defaultdict(collections.Counter); own=collections.defaultdict(collections.Counter)
for f,d in P.items():
    for e in d['editions']:
        if e.get('imprint'): raw[nz(e['imprint'])][e['imprint']]+=1; own[nz(e['imprint'])][e.get('publisher') or '']+=1
best=lambda s:(raw[nz(s)].most_common(1)[0][0] if raw.get(nz(s)) else s)
# 書き方だけの違い・版の名前がそのまま入っている物 = 触らない
SKIPNOW={nz(x) for x in ['エスケープコミックス','アニメージュコミックス→x','コミックスピラ','マッグガーデンコミック avarusシリーズ','まんがタイムKRコミックス','ゴマブックス','ウィングス・コミック文庫','Re;zz comics','カムイ伝全集','サンスペシャルコミックス','Coro coroアニキcomics','Magazine Edge KC','てんとう虫コミックス〔スペシャル〕','アクションコミックス コミックハイブランド','Alice in Wonderland Picture Book','小学館コミック文庫','Complete Blend','復刊ドットコム→x','ビーボーイコミックス','サンワイドコミックス']}
SKIPSTEM={'samurai-time-slipper','card-kyaputaa-sakura','ao-no-jidai','sangokushi-sentaro-1980','chiisana-koi-no-monogatari','hiyaku-monogatari','sachiko-to-kaminari','shina-dark','greed-packet-unlimited','kamuidendainibu','genji-monogatari-2023','waga-seishun-no-arcadia'}
NAME={'hmb':'ホーム社漫画文庫','kcdx':'KCデラックス','コミックねこぱんちコミックス全1':'ねこぱんちコミックス','ねこぱんちコミックスねこの奇本':'ねこぱんちコミックス','小学館クリエイティブ復刻':'','書籍扱いコミックス単行本':'','書籍扱い楽園コミックス':'楽園コミックス','高橋葉介作品集9':'高橋葉介作品集','高橋葉介作品集4':'高橋葉介作品集','コミックボンボンkc':'講談社コミックスボンボン','1':'','手塚治虫・あかしや書房傑作選シリーズ':'手塚治虫・あかしや書房傑作選シリーズ','あかしや書房傑作選シリーズ':'手塚治虫・あかしや書房傑作選シリーズ','手塚治虫あかしや書房傑作選シリーズ':'手塚治虫・あかしや書房傑作選シリーズ','kaiohshacomicsgushcomics':'GUSH COMICS'}
NAME.update({'fukkan.com':'','TENTŌMUSHI COMICS SPECIAL':'てんとう虫コミックススペシャル','さくらコミックス. 日本漫画家名作シリーズ. Mori Masaki best selection':'さくらコミックス','King series. 漫画スーパーワイド':'King series','樹村みのり作品集 : 少女編':'樹村みのり作品集'}); NAME={nz(k):v for k,v in NAME.items()}
def ver_name(e):
    im=nf(e.get('imprint')); lb=nf(e.get('label'))
    return nz(im)==nz(lb) and lb!='通常版' or bool(re.search(r'年版|\((?:19|20)\d\d|版\(|完全版|復刻版|普及版|集成\(',im)) or im in('豪華版','愛蔵版','2009年版')
rows=[]; SEEN=set(); c=collections.Counter()
HAND={'uchuu-kazoku-carlvinson','tetsuwan-birdy','ookami-jingisukan','gomiyashiki-to-toipuudoru-to-watashi','genji-monogatari-2023','genji-monogatari-masaki-1983','kozame-kaikyou','waga-seishun-no-arcadia','kamuidendainibu','shina-dark','greed-packet-unlimited','onii-sama-e','shigatsukaidan','iraka-no-nami','cross-2002'}
def add(st,ei,now,right,why):
    if st in HAND: return
    if (st,ei) in SEEN: return
    SEEN.add((st,ei))
    d=P[st+'.yml']; e=d['editions'][ei]
    if nz(now)==nz(right) and now!=right and right: c['書き方だけ']+=1
    if (e.get('imprint') or '')==right: return
    ids=[str(v['isbn13']) for v in e['volumes'] if v.get('isbn13')]
    k=[ids[0],ids[len(ids)//2],ids[-1]] if ids else []
    rows.append(dict(stem=st,slug=d['slug'],ei=ei,type=e['type'],label=e.get('label'),now=e.get('imprint'),right=right,why=why,isbn=list(dict.fromkeys(k)),pub=e.get('publisher') or '',n=len(ids),title=d['title'],intab=(st,ei) in inT)); c[why]+=1
skipped=[]
for o in O:
    e=P[o['stem']+'.yml']['editions'][o['ei']]
    if ver_name(e): skipped.append((o,'版の名前')); continue
    if o['stem'] in SKIPSTEM or nz(o['now']) in SKIPNOW: skipped.append((o,'書き方だけ・個別')); continue
    if not(o['x']>=.4*o['n'] or o['x']>=5): skipped.append((o,'根拠の本が少ない')); continue
    r=o['to']; k=nz(r)
    ev=' '.join(nf(x[0]).lower() for x in o['rk']+o['nd'])
    if k==nz('その他') or k==nz('書籍扱いコミックス単行本'):
        alt=[x[0] for x in o['nd']+o['md'] if nz(x[0]) not in(nz('その他'),nz('書籍扱いコミックス単行本'),nz('小学館クリエイティブ復刻'))]; r=best(alt[0]) if alt else ''
    elif k in NAME: r=NAME[k]
    elif k==nz('FC') and o['pub']=='祥伝社': r='フィールコミックス'
    if o['pub']=='一迅社' and 'zero' in ev and 'sum' in ev: r='ZERO-SUMコミックス'
    elif o['pub']=='一迅社' and 'rex' in ev: r='REXコミックス'
    elif o['pub']=='スタジオDNA' and 'zero' in ev: r='ZERO-SUMコミックス'
    r=re.sub(r'^\[(.*)\]$',r'\1',r)
    add(o['stem'],o['ei'],o['now'],r,'中の本に1冊も無い')
for st,r in {'denpa-odyssey':'','hatarake-onee-san':'','uchuusenkanyamato':'','hikarishuppatsu-shinkou':'','hitsuji-no-uta':'バーズコミックス','omega-7':'ドリマガcomics'}.items():
    for o in O:
        if o['stem']==st: add(st,o['ei'],o['now'],r,'中の本に1冊も無い')
# 2) 中の本に名前の記録が無く、別の社のレーベルが付いている → 空に
for f,d in P.items():
    st=f[:-4]
    for ei,e in enumerate(d['editions']):
        now=e.get('imprint'); p=e.get('publisher') or ''
        if not now or not p or p=='不明': continue
        V=[str(v['isbn13']) for v in e['volumes'] if v.get('isbn13')]
        if not V or any(any(LB.get(i,[[],[],[]])) for i in V): continue
        q=own[nz(now)]; n=sum(q.values()); top,m=q.most_common(1)[0]
        if n>=8 and m>=.8*n and top!=p and q.get(p,0)<=max(1,.03*n) and st not in('yamato-wa-koi-no-mahoroba',): add(st,ei,now,'','別の社のレーベル')
# 3) 組で決めた物(雑誌の名前・社の名前・文庫の中の分類などがレーベルの欄に入っている)
have={(r['stem'],r['ei']) for r in rows}
ODD={nz(x) for x in ['コミック版','チャオ','ちゃお','チヤオ','FC','モーニング','アフタヌーン','ヤンマガ','アスキー・メディアワークス','アスキー ・ メディア ワークス','UJウルトラYJC','YJヤンジャンYJC','[Silkyシリーズ]','サスペンス＆ミステリー','ミステリーシリーズ','バーガーKC','手塚治虫作品集','少女フレンド/少年マガジンオリジナル版作品集5','楳図かずおゴシックホラー珠玉作品集','イロメ','古事記','映画編','4コマkingsぱれっとcomics','マンガくんコミックス','裏少年サンデーコミックス','てんとう虫コミックス','あすかコミックスDX','Kadokawa Comics A','花とゆめCOMICS','花とゆめコミックス','秋田文庫','集英社アニメシリーズ']}
PAIR={('コミック版','集英社文庫'):'集英社文庫 コミック版',('コミック版','中公文庫'):'中公文庫コミック版',('てんとう虫コミックス','コロコロドラゴンコミックス'):'コロコロドラゴンコミックス',('あすかコミックスDX','竹宮恵子全集'):'竹宮恵子全集',('裏少年サンデーコミックス','マンガワンコミックス'):'マンガワンコミックス',('マンガくんコミックス','少年ビッグコミックス'):'少年ビッグコミックス',('Kadokawa Comics A','アクションコミックス'):'アクションコミックス',('花とゆめCOMICS','MF文庫'):'MF文庫',('花とゆめコミックス','プリンセスコミックスエクセレント'):'プリンセスコミックス・エクセレント',('秋田文庫','Akita top comics'):'Akita top comics',('モーニング','ワイドKC'):'ワイドKC',('アフタヌーン','ワイドKC'):'ワイドKC',('ヤンマガ','ワイドKC'):'ワイドKC',('ちゃお','フラワーコミックス'):'ちゃおフラワーコミックス',('チャオ','フラワーコミックス'):'ちゃおフラワーコミックス',('チヤオ','フラワーコミックス'):'ちゃおフラワーコミックス',('UJウルトラYJC','ヤングジャンプコミックスウルトラ'):'ヤングジャンプ・コミックス・ウルトラ',('YJヤンジャンYJC','ヤングジャンプコミックス'):'ヤングジャンプ・コミックス',('4コマkingsぱれっとcomics','REXコミックス'):'REXコミックス'}
PAIR={(nz(a),nz(b)):c2 for (a,b),c2 in PAIR.items()}
only={nz(x) for x in ['4コマkingsぱれっとcomics','てんとう虫コミックス','あすかコミックスDX','裏少年サンデーコミックス','マンガくんコミックス','Kadokawa Comics A','花とゆめCOMICS','花とゆめコミックス','秋田文庫','集英社アニメシリーズ']}   # 組が当たる時だけ
rest=[]
for f,d in P.items():
    st=f[:-4]
    for ei,e in enumerate(d['editions']):
        now=e.get('imprint'); k=nz(now)
        if not now or (st,ei) in have: continue
        num=bool(re.fullmatch(r'\d+',nf(now)))
        if k not in ODD and not num: continue
        V=[str(v['isbn13']) for v in e['volumes'] if v.get('isbn13')]; X=[LB[i] for i in V if i in LB]
        a=collections.Counter(nz(re.split(r'\. ',x)[0]) for L in X for x in L[0][:1]); b=collections.Counter(nz(re.split(r'\. ',x)[0]) for L in X for x in L[1][:1])
        sp={}
        for L in X:
            for x in L[0][:1]+L[1][:1]: sp.setdefault(nz(re.split(r'\. ',x)[0]),re.split(r'\. ',x)[0])
        ta=a.most_common(1)[0] if a else (None,0); tb=b.most_common(1)[0] if b else (None,0)
        hit=None
        for q,m,N in ((ta[0],ta[1],sum(a.values())),(tb[0],tb[1],sum(b.values()))):
            if q and m>=.6*N and m>=.4*len(V):
                for (x,y),z in PAIR.items():
                    if x==k and (q==y or q.startswith(y)): hit=z
        if hit is None and (k not in only) and ta[0] and ta[1]>=.6*sum(a.values()) and ta[1]>=.4*len(V) and ta[0]!=k and sum(raw[ta[0]].values())>=3 and nz(e.get('publisher') or '')!=ta[0]: hit=best(sp[ta[0]])
        if hit is None and (k not in only) and tb[0] and tb[1]>=.6*sum(b.values()) and tb[1]>=.4*len(V) and tb[0]!=k and sum(raw[tb[0]].values())>=3: hit=best(sp[tb[0]])
        if hit and k in only and tb[0]==k: hit=None   # 国会も今の名前と言う版は変えない
        if hit is None:
            if k not in only: rest.append((st,e.get('label'),now,e.get('publisher'),ta,tb,len(V)))
            continue
        add(st,ei,now,hit,'レーベルでない名前')
# 4) 一覧に在る「一部だけ合う」版のうち、ほとんどの巻が別のレーベルの物
PART={'agartha':'ヤングジャンプ・コミックス・ウルトラ','aru-hazu-no-nai-umi':'ウィングス・コミックス','birth':'バーズコミックス','dungeon-battle-royale':'マンガBANGコミックス','isekai-no-suit-to-shite-kuni-ni-manekareta-kedo-kotowatte-heishi-kara-hajimeru-koto-ni-shita':'マンガBANGコミックス','honto-ni-atta-reibai-sensei':'ライバルKC','kouchuu-tar-mushi-king':'てんとう虫コミックススペシャル','kurebatesu':'MFコミックス アライブシリーズ','oi-pii-tan':'ワイドKC','shin-megami-tensei-kaan':'BEAM COMIX','shippo-ga-tomodachi':'YOU漫画文庫','zoe':'Asahiコミックス'}
for o in G5:
    if o['ok'] and o['intab'] and o['stem'] in PART and (o['stem'],o['ei']) not in {(r['stem'],r['ei']) for r in rows}: add(o['stem'],o['ei'],o['now'],best(PART[o['stem']]),'ほとんどの巻が別のレーベル')
def tab(st,lab): return next(i for i,e in enumerate(P[st+'.yml']['editions']) if e.get('label')==lab)
for st,lab,r in [('jientoruman','文庫版','MF文庫'),('asunarozaka','通常版','講談社コミックスミミ'),('tenshitachi-no-machi','通常版','YOUコミックス')]:
    ei=tab(st,lab); rows=[x for x in rows if (x['stem'],x['ei'])!=(st,ei)]; SEEN.discard((st,ei)); add(st,ei,P[st+'.yml']['editions'][ei].get('imprint'),best(r),'1件ずつ')
pickle.dump((rows,skipped,rest),open('.cache/fix1228/g9.pkl','wb'))
print(len(rows),'頁',len({r['stem'] for r in rows}),c); print('一覧に在った版',sum(r['intab'] for r in rows))
print('見送り',collections.Counter(w for _,w in skipped)); print('レーベルでない名前で決まらず',len(rest),collections.Counter(r[2] for r in rest).most_common(12))
print('空にする',sum(1 for r in rows if not r['right']))
pr=collections.Counter((r['now'],r['right']) for r in rows if r['why']=='レーベルでない名前'); print(len(pr)); 
for k,n in pr.most_common(80): print(n,k)
