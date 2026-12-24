import re,json,yaml,gzip,difflib,collections,sys,time
src=open('.cache/slugchk.py',encoding='utf-8').read().split("import difflib")[0]; exec(src)
nk=lambda k:nz(rom(re.sub(r'\s','',k or '')))
R=lambda a,b:difflib.SequenceMatcher(None,a,b,autojunk=False).ratio()
base={}
for r in csv.DictReader(open('docs/production-diagnostics/slug-dict-bug-pages.tsv',encoding='utf-8'),delimiter='\t'):
    if r['public_slug'] in I: base[r['public_slug']]=r['corrected_slug']
# 追加規則: (名前, 題の条件, slugの置換)
T=r'(?<![a-z])';E=r'(?![a-z])'
RU=[('恋愛=love','恋愛|れんあい',T+'love'+E,'renai'),('暮らす=class','くらす|暮らす|暮す',T+'class'+E,'kurasu'),('くらい=cry','くらい|昏い|暗い|喰らい',T+'cry'+E,'kurai'),
('戦士=suit','戦士|せんし',T+'suit'+E,'senshi'),('社員=shine','社員',T+'shine'+E,'shain'),('勝/翔=show','[翔勝将章証笑粧小少]',T+'show'+E,'shou'),
('おっさん=otsu-san','おっさん|オッサン',T+'otsu-san'+E,'ossan'),('坊っちゃん=botsu-chan','坊っちゃん|ぼっちゃん',T+'botsu-chan'+E,'bocchan'),
('出産=shutsu-san','出産',T+'shutsu-san'+E,'shussan'),('機動/軌道=mobile','軌道|機動(?!戦士|警察)',T+'mobile'+E,'kidou'),('今世=konsei','今世',T+'konsei'+E,'konse'),
('される=dekiaisareru','れ',T+'dekiaisare(ru|temasu)'+E,r'sare\1'),('追放=tsuihousareta','追放',T+'tsuihousareta-(sa|shi|su)',r'tsuihou-\1'),('追放=tsuihousareta2','追放(?!された)',T+'tsuihousareta'+E,'tsuihou'),
('王女=joou','王女|皇女|おうじょ',T+'joou'+E,'oujo'),('男子=otoko','男子',T+'otoko'+E,'danshi'),('一緒=isshokenmei','一緒|いっしょ(?!う?けんめ)|いっしょに',T+'isshokenmei'+E,'issho'),
('日和=hiyori','日和|びより',T+'hiyori'+E,'biyori'),('さんち=san','さんち|さん家|さんちの',T+'san'+E,'sanchi'),('列伝=rendetsu','[列烈]伝',T+'rendetsu'+E,'retsuden'),('ですが=desu','ですが',T+'desu'+E,'desuga'),
('なぜか=naze','なぜか|何故か',T+'naze'+E,'nazeka'),('刑事=deka','刑事',T+'deka'+E,'keiji'),('金色=konjiki','金色|黄金色|きんいろ',T+'konjiki'+E,'kiniro'),('理由=wake','理由',T+'wake'+E,'riyuu'),('理由=riyuu(逆)','理由',T+'riyuu'+E,'wake'),('女子高生','女子高生',T+'joshi-joshikousei'+E,'joshi-kousei'),('株式会社','会社',T+'kaisha'+E,'gaisha'),('君=kun','^君|君の',T+'kun-no','kimi-no'),('竜=ryuu→tatsu','[竜龍]',T+'ryuu'+E,'tatsu')]
cand={s:(c,'一覧') for s,c in base.items()}
for s,r in I.items():
    if s in base: cs=base[s]; why='一覧'
    else: cs=s; why=''
    k=nk(r['title_kana']); 
    if not k: continue
    for n,tr,a,b in RU:
        if not re.search(tr,r['title']) or not re.search(a,cs): continue
        hit=0
        for m in reversed(list(re.finditer(a,cs))):   # 1か所ずつ・読みに近づく所だけ
            c2=cs[:m.start()]+m.expand(b)+cs[m.end():]
            if R(nz(c2),k)>R(nz(cs),k)+1e-9: cs=c2; hit=1
        if hit: why+='+'+n
    if cs!=s and why!='一覧': cand[s]=(cs,why)
print('候補',len(cand),collections.Counter(x for _,w in cand.values() for x in w.split('+') if x).most_common(60))
# NDL
p2f=yaml.load(open('data/seeds/slug-overrides.yml',encoding='utf-8'),yaml.CSafeLoader)
PX=json.load(open('.cache/isbn-page-index.json',encoding='utf-8')); want={i:sl for i,v in PX.items() for sl in v if sl in cand}
nd=collections.defaultdict(collections.Counter); rx=re.compile(r'97[89]\d{10}'); t0=time.time()
for l in gzip.open('.cache/ndl-dump/all.jsonl.gz','rt',encoding='utf-8'):
    m=re.search(r'"isbn": \[([^\]]*)\]',l)
    if not m: continue
    h=[x for x in rx.findall(m[1]) if x in want]
    if h:
        d=json.loads(l)
        for t in d['title']:
            if t.get('kana'): nd[want[h[0]]][re.sub(r'\s','',t['kana'])]+=1
print('NDL読みあり',len(nd),round(time.time()-t0))
out=[]
for s,(c,w) in cand.items():
    r=I[s]; N=nd.get(s); v='読みなし'
    if N:
        a=max(R(nz(s),nk(x)) for x in N); b=max(R(nz(c),nk(x)) for x in N); v='NDL新' if b>a+1e-9 else 'NDL旧' if a>b+1e-9 else 'NDL同'
    out.append(dict(slug=s,new=c,why=w,title=r['title'],kana=r['title_kana'],ndl=N.most_common(1)[0][0] if N else '',v=v,vols=r['total_volumes'],clash=('頁' if c in I else '')))
json.dump(out,open('.cache/slugext.json','w',encoding='utf-8'),ensure_ascii=False)
print(collections.Counter(o['v'] for o in out)); print('衝突',sum(bool(o['clash']) for o in out))
