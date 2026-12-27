# -*- coding: utf-8 -*-
"""「まず2と3終わらせて」(2026-12-27): 2=漫画でない疑いの28頁(外す20+前からの裁定で3・残して直す8) / 3=同じ作者の頁が2つに割れている組。
  python .cache/fix1227/apply10.py        空運転
  python .cache/fix1227/apply10.py --go   書く(控え .cache/fix1227/bak/10__* と v2bak7/)"""
import io,json,os,re,shutil,sys,pickle,collections,yaml
os.chdir('.'); sys.path.insert(0,'.cache/fix1227'); sys.path.insert(0,'scripts')
from apply3jl import jl
import _kana_rules as KR
GO='--go' in sys.argv; AT='2026-12-27'; B='.cache/fix1227/bak/10__'; S=lambda n:'data/seeds/'+n
R=lambda p:io.open(p,encoding='utf-8',newline='').read(); L=lambda t:yaml.load(t,Loader=yaml.CSafeLoader); q=lambda s:json.dumps(s,ensure_ascii=False)
G='ユーザ Go「まず2と3終わらせて。」(2026-12-27)'
N=pickle.load(open('.cache/fix1227/now.pkl','rb')); mb=pickle.load(open('.cache/bulk27/madb.pkl','rb')); O={n:v[0] for n,v in json.load(io.open('.cache/fix1227/akeys-old.json',encoding='utf-8')).items()}
out={}; logs=collections.defaultdict(list); st=collections.Counter(); touch=set()
def log(n,**k): logs[S(n)].append({**k,'go':k.get('go',G),'at':AT,'backup':'.cache/fix1227/bak (10__)','reversible':True})
def tail(p):
    s=out.get(p) or R(p); nl='\r\n' if '\r\n' in s[:5000] else '\n'
    return (s if s.endswith('\n') else s+nl),nl
# ── 2a) 外す
NF='非漫画(フィルムコミック/劇場版)'; W23='海外コミックの日本語訳は載せない(2026-12-23 の裁定「新しく来ても外す」)'
DROP={'atta-2':('anthology','懐かしい物を題材に何人もの作者(さとうげん・島本和彦・千之ナイフ・永野のりこ ほか)が描いた寄せ集め'),
'choco-banana':('non_manga','読者のイラスト投稿雑誌'),'doujinshi-doujin-sofuto-nyuushu-manual':('non_manga','同人誌の通信販売の案内'),
'finding-dory':(NF,'映画の絵を並べた本'),'finding-nemo':(NF,'映画の絵を並べた本'),'zootopia':(NF,'映画の絵を並べた本'),
'goomanisuto-daipaateii':('non_manga','『ゴーマニズム宣言』の読者の手紙を集めた本'),'hagaki-suit-janpudan':('non_manga','読者の投稿はがきの本(国会図書館の分類 049.1)'),
'jump-housoukyoku':('non_manga','『週刊少年ジャンプ』の読者投稿コーナーの本'),'yamafujishoujinonigaoejuku':('non_manga','似顔絵の投稿の本'),
'haikei-catalog-mangaka-animeetaa-hikkei-no-shashin-shiryoushuu':('non_manga','漫画家・アニメーター向けの写真資料集'),
'kiseki-taiken-anbiribaboo':('anthology','テレビ番組の編・480円416頁のコンビニ向けの寄せ集め'),'kuma-no-puu-san':('foreign_comic_translation','アメリカの新聞漫画の日本語訳'),
'machine-head':('anthology_magazine','何人もの作者が描く漫画の雑誌(SUPER COMIC WORKSHOP・全7号)'),'manga-koshien-book-baajon':('anthology','高校生の漫画の大会の作品集'),
'meiji-no-ibuki':('anthology','明治の風刺画の寄せ集め(国会図書館の分類 KC486)'),'ryuuken':(NF,'映画の場面写真の本'),
'sangokushi-ni-kike':('anthology','雑誌に載った何人もの作者の短編14編(コミック三国志マガジン編集部 編)'),
'sesou-manga-de-shiru-chuugoku':('anthology','中国の新聞の風刺漫画の寄せ集め'),'sugata-sanshirou-1987':('非漫画(アニメコミック)','アニメの絵の本(新潮文庫 名作アニメシリーズ)'),
'gyakkyounimakenaichaariiburaun':('foreign_comic_translation',W23),'peanuts-moving-book':('foreign_comic_translation',W23),'mikkii-no-itsudemo-happy':('foreign_comic_translation',W23)}
own=collections.defaultdict(set); bykey=collections.defaultdict(set)
for f,p in N.items():
    for e in p['editions']:
        for v in e['volumes']: own[v.get('isbn13')].add(f[:-4])
for i,l in mb.items():
    for z in l: bykey[z[1]].add(i)
p=S('non-manga-drop.yml'); s,nl=tail(p); have={e.get('series_key') for e in L(s)['non_manga']}
def dropkey(k,reason,note):
    global s
    assert k not in have,k; have.add(k); s+=f'- series_key: {q(k)}{nl}  reason: {reason}{nl}  note: {q(note)}{nl}'; st['外す鍵']+=1
for f,(rs,why) in DROP.items():
    d=N[f+'.yml']; ks=sorted({z[1] for e in d['editions'] for v in e['volumes'] for z in mb.get(v.get('isbn13'),[])}); assert ks,f
    for k in ks:
        o={x for i in bykey[k] for x in own.get(i,())}-{f}; assert not o,(f,k,o)
        dropkey(k,rs,f"『{d['title']}』頁 {d['slug']}: {why}。{G}")
    log('nonmanga-drop-changelog.jsonl',op='non-manga-drop',slug=d['slug'],stem=f,reason=why,seeds=['non-manga-drop.yml']); st['外す頁']+=1
k4='name:コミックゲーメスト編集部|name:ヴァンパイアハンター|sub:4コマ決定版'; assert bykey[k4]=={'9784881991831'},bykey[k4]
dropkey(k4,'anthology',f"『ヴァンパイアハンター 4コマ決定版』(9784881991831・コミックゲーメスト編集部 編): 4コマの寄せ集め。藤田丈士『ヴァンパイアハンター』の1巻の所に入っていた。{G}")
log('nonmanga-drop-changelog.jsonl',op='non-manga-drop-volume',slug='vampire-hunter',isbn13='9784881991831',reason='4コマの寄せ集めが1巻の所に入っていた(本当の1巻 9784881991947)',seeds=['non-manga-drop.yml'])
out[p]=s; touch|={'vampire-hunter'}
# ── 2b) 残して直す: 巻
p=S('edition-overrides.json'); E,Ed=jl(p); T='https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/'
V=lambda n,i,d,t=None,c=None:{'number':n,'asin':None,'isbn13':i,'cover_url':c,'release_date':d,**({'title_display':t} if t else {})}
NEW={'comic-kumamon':{'editions':[{'type':'standard','label':'通常版','publisher':'朝日新聞出版','volumes':[V(1,'9784022511706','2014-05'),V(2,'9784022512772','2015-04'),V(3,'9784022513762','2016-04','毎日が宝物編'),V(4,'9784022514684','2017-04','熊本から元気を編'),V(5,'9784022515452','2018-04','笑う門には福来る編'),V(6,'9784022516077','2019-04-19','明日に向かって走ろう編',T+'6077/9784022516077.jpg?_ex=300x300'),V(7,'9784022516787','2020-04-20','春の訪れ編'),V(8,'9784022517562','2021-04-20','美味しいものいっぱい編',T+'7562/9784022517562_1_2.jpg?_ex=300x300'),V(9,'9784022518217','2022-04-20','新しい出発編')]}],'year_started':2014,'year_ended':2022,'note':'巻が2冊だけで番号もずれていた(2016年の巻が1巻)。国会図書館・楽天で全9冊を確かめて並べた。'+G},
'tonari-no-kopanda':{'editions':[{'type':'standard','label':'通常版','publisher':'アーティストハウスパブリッシャーズ','volumes':[V(1,'9784862340443','2006-07'),V(2,'9784862340627','2006-12','生きざま編')]}],'note':'2冊目「生きざま編」(国会図書館 2006.12)を足した。'+G}}
for k,v in NEW.items():
    assert k not in E,k; assert any(d['slug']==k for d in N.values()); E[k]=v; log('edition-overrides-changelog.jsonl',op='volumes-complete',slug=k,before=[(x['number'],x['isbn13']) for e in N[k+'.yml']['editions'] for x in e['volumes']],after=[(x['number'],x['isbn13']) for x in v['editions'][0]['volumes']],evidence=v['note']); touch.add(k); st['巻を直す頁']+=1
out[p]=Ed(E)
# ── 2c) Moegi 文庫版を元の頁へ
p=S('extra-editions.yml'); s,nl=tail(p); assert 'moegi-sensation' not in L(s)['extra']
s+=nl.join(["  'moegi-sensation':","  - imprint: '冬水社文庫'","    label: '文庫版'","    publisher: 冬水社","    type: bunkobon","    volumes:","    - isbn13: '9784887419223'","      number: 1","      release_date: '2009-07-20'","    - isbn13: '9784887419230'","      number: 2","      release_date: '2009-07-20'","    note: '2026-12-27: 作者欄が「戸川?友」と化けて別の頁になっていた。戸川視友『Moegi・せんせーしょん!』の文庫版(国会図書館 1・2 / 2009-07-20)。ユーザ Go「まず2と3終わらせて。」'"])+nl; out[p]=s
p=S('page-dedup.yml'); s,nl=tail(p); assert 'moegi-sensation-2009' not in s
s+=f"- drop: moegi-sensation-2009{nl}  canonical: moegi-sensation{nl}  title: MOEGI・せんせーしょん!{nl}  isbns: 2{nl}  note: '{AT} 同じ作品の文庫版が別の頁になっていた(作者欄が「戸川?友」と化けていた)。元の頁の文庫版にまとめた。{G}'{nl}"; out[p]=s
p='data/slug-aliases.yml'; s,nl=tail(p); assert '\nmoegi-sensation-2009:' not in s; s+=f'moegi-sensation-2009: moegi-sensation{nl}'; out[p]=s
log('samename-dedup-changelog.jsonl',op='page-merge',slug='moegi-sensation-2009',into='moegi-sensation',isbns=['9784887419223','9784887419230'],evidence='同じ題・元の書誌の作者欄「戸川?友」=戸川視友・国会図書館に冬水社文庫 1・2(2009-07-20)'); touch.add('moegi-sensation')
# ── 2d) 作者
W=lambda n,r:{'name':n,'role':r}
AU={'comic-kumamon':([W('サダタロー','artist')],[W('熊本県','監修'),W('小山薫堂','監修')],'ウィキペディア(サダタロー・くまモン): 熊本日日新聞のくまモン4コマは2014年4月1日からサダタローが執筆(1巻に入っている2013年度の分の作画者は記録なし) / 国会図書館: 熊本県, 小山薫堂 監修'),
'tonari-no-kopanda':([W('カーラ・カリーナパンダプロジェクト','editor')],[W('網網','監修'),W('So-netとなりのこぱんだプロジェクト','編')],'国会図書館: 網網 監修・カーラ・カリーナパンダプロジェクト 編(生きざま編は So-netとなりのこぱんだプロジェクト 編)'),
'kattobi-demae-bouya':([W('真野稔裕','artist')],[W('出前コミック製作委員会','編')],'ウィキペディア(出前一丁): 作画は「七つのマーブル」の真野稔裕 / 国会図書館: 出前コミック製作委員会 編'),
'chuugoku-gekiga-sonshi-no-heihou':([W('陳舜臣','editor')],[W('陳舜臣','訳・監修')],'国会図書館: 陳舜臣 訳・監修。中国の漫画の訳で、日本版に絵の作者の名前が無い'),
'chuugoku-gekiga-sangokushi':([W('陳舜臣','editor')],[W('陳舜臣','監訳')],'国会図書館: 陳舜臣 監訳(「作・画」ではない)。孫子の兵法と同じ形にそろえる'),
'kujirahama-danshi-koukou-engee-bu':([W('さんかく。','writer_artist')],[],'国会図書館: 作者見出し「さんかく, pub. 2021」・本の表記「さんかく。 著」(3冊とも)。「さんかく」は別の人'),
'rinjin-no-onii-san':([W('さんかく。','writer_artist')],[],'国会図書館: 作者見出し「さんかく, pub. 2021」・本の表記「さんかく。 著」。「さんかく」は別の人')}
p=S('author-overrides.json'); raw=R(p); X=json.loads(raw); assert json.dumps(X,ensure_ascii=False,indent=1)+('\n' if raw.endswith('\n') else '')==raw.replace('\r\n','\n')
sl={d['slug']:f[:-4] for f,d in N.items()}
for k,(a,c,why) in AU.items():
    assert k in sl and k not in X,k; X[k]={'authors':a,'credits':c,'_src':why+f' ({AT})'}; log('author-overrides-changelog.jsonl',op='author-credit-fix',slug=k,before=N[sl[k]+'.yml']['authors'],after=X[k],evidence=why); touch.add(sl[k]); st['作者を直す頁']+=1
t=json.dumps(X,ensure_ascii=False,indent=1)+('\n' if raw.endswith('\n') else ''); out[p]=t.replace('\n','\r\n') if '\r\n' in raw[:3000] else t
# ── 2e) くまモンのあらすじ・キャッチ(3巻目の紹介だった)
for n,k,new in (('synopsis-slug-ja.json','synopsis','熊本の新聞に毎日載っている4コマ漫画の単行本。たけのこに背中をつつかれて目を覚ます春、入道雲をソフトクリームに見立てて大はしゃぎする夏。熊本県のキャラクター、くまモンののんびりした毎日を、季節の移ろいとともに描く。'),('catch-ja.json','catch','熊本の新聞で毎日会える、くまモンの4コマ。季節ごとののんびりした日々に、読むだけで心がほぐれる。')):
    p=S(n); j,d=jl(p); assert isinstance(j.get('comic-kumamon'),str); log('audit-fix-changelog.jsonl',op=k+'-rewrite',slug='comic-kumamon',before=j['comic-kumamon'],after=new,evidence='楽天の1巻の紹介文(前の文は3巻目の紹介)'); j['comic-kumamon']=new; out[p]=d(j)
# ── 2f) 残す物の控え
p='docs/production-diagnostics/anthology-credits-ack.tsv'; s,nl=tail(p)
for k,w in (('koojiji-en','1人の作者(相原コージ)の4コマ。「編」は本人'),('megami-no-mita-yume','1つの話の合作・1人の選集・3人以下'),('kattobi-demae-bouya','作画は1人(真野稔裕)。「編」は製作委員会'),('tonari-no-kopanda','1つの漫画ブログの本。「編」はブログの運営')):
    assert f'\n{k}\t' not in s; s+=f'{k}\t{w}{nl}'
out[p]=s
# ── 3) 同じ作者 (選ぶ名前, 残すアドレス, [ほかの書かれ方], 根拠)
A=[('くら☆りっさ','kurarissa',['くら・りっさ'],'国会図書館の作者見出しが同じ・本の表記は くら☆りっさ'),('さいとう・プロ','saitoupuro',['さいとうプロ'],'さいとう・たかをの同じ会社'),
('じゃんぽーる西','janporunishi',['じゃん・ぽーる西'],'国会図書館の作者見出しが同じ・本の表記は じゃんぽーる西'),('なかはら・ももた','nakaharamomota-2',['なかはら★ももた'],'ウィキペディアに別名として載る同じ作者'),
('ゴツボ☆マサル','gotsubomasaru',['ゴツボマサル'],'国会図書館の作者見出しが同じ'),('スタジオ・ファンタジア','sutajiofantajia',['スタジオファンタジア'],'同じ会社'),('スパイク・チュンソフト','supaikuchunsofuto',['スパイクチュンソフト'],'同じ会社'),
('ダイナミックプロ','dainamikkupurodakushon-2',['ダイナミック・プロ'],'永井豪の同じ会社・本の表記は ダイナミックプロ'),('ルビーパーティー','rubipatei',['ルビー・パーティー'],'コーエーテクモの同じチーム'),('愁☆一樹','shuukazuki',['愁一樹'],'国会図書館の作者見出しが同じ'),
('漫☆画太郎','mangatarou',['漫・画太郎'],'国会図書館の作者見出しが同じ'),('片倉・狼組・政憲','katakuraookamigumimasanori',['片倉狼組政憲'],'国会図書館の作者見出しが同じ'),('秋★枝','akieda',['秋・枝'],'国会図書館の作者見出しが同じ'),
('紅月りと。','kouzukirito',['紅月りと'],'国会図書館の作者見出しが同じ・本の表記は 紅月りと。'),('結うき。','yuuki',['結うき'],'国会図書館の作者見出しが同じ・本の表記は 結うき。'),('みゅーな**','myuna',['みゅーな'],'国会図書館の作者見出しが同じ・本の表記は みゅーな**'),
('JET','jietto',['Jet'],'国会図書館の作者見出しが同じ・楽天とウィキペディアは JET'),('月ヶ瀬ゆりの','tsukigaseyurino',['月ケ瀬ゆりの'],'国会図書館の作者見出しが同じ(ヶの大小だけ)'),('吉田薫','yoshidakaoru-2',['吉田薫（漫画家）'],'国会図書館の作者見出しが同じ(かっこは見出しの注記)')]
C=[('D.P','deipi',['D．P'],'国会図書館の作者見出しが同じ'),('GoRA','gora-2',['Gora'],'国会図書館の作者見出しが同じ'),('HaccaWorks*','hakkawakusu',['Hacca Works*','Hacca Works'],'同じゲームのチーム(花帰葬・あかやあかしやあやかしの)'),('M.A.T.','emueitei',['M・A・T'],'本の表記は M.A.T.'),
('YUTTOU','yuttou',['Yuttou'],'国会図書館の作者見出しが同じ・本の表記は YUTTOU'),('『アズールレーン』運営','azururenunei',['「アズールレーン」運営'],'同じ運営・かっこの種類だけ'),('い～どぅ～','idou-2',['い〜どぅ〜'],'波線の字の種類だけ'),('芙～みん','fumin',['芙〜みん'],'波線の字の種類だけ'),
('くりおね。','kurione',['くりおね'],'国会図書館の作者見出しが同じ・本の表記は くりおね。'),('ひな。','hina',['ひな'],'国会図書館の作者見出しが同じ・本の表記は ひな。'),('ちくわ。','chikuwa',['ちくわ'],'本の表記はどれも ちくわ。'),('槇えびし','makiebishi',['槙えびし'],'国会図書館の作者見出しが同じ・今の本の表記は 槇えびし'),
('斎藤栄一','saitoueiichi',['斉藤栄一'],'国会図書館の作者見出しが同じ(1952年生まれ)'),('矢澤和重','yazawakazushige',['矢沢和重'],'国会図書館の作者見出しが 矢澤, 和重'),('宮成樂','miyanarigaku',['宮成楽'],'国会図書館の作者見出しが 宮成, 樂'),('白瀬岬','shirasemisaki',['白瀨岬'],'国会図書館の作者見出しが同じ・本の表記は 白瀬岬'),
('楢崎ねねこ','narazakineneko',['楢󠄀崎ねねこ'],'見えない字の違いだけ'),('四葉夕卜','yotsubayuuto',['四葉夕ト'],'国会図書館の作者見出しが 四葉, 夕卜(カタカナのトの書き写し)'),('MEE','miikun',['Mee','みいくん'],'ウィキペディア: MEE(みいくん)の作品に東京バトル・はいぱーぽりす・ラックマスターが載る'),('SOW','sou-3',['Sow'],'ウィキペディア: SOW の作品に剣と魔法の税金対策・うしろのぼたんさんが載る'),
('けんたろう','kentarou',['けんたろう（漫画家）'],'国会図書館の作者見出しが同じ(かっこは見出しの注記)'),('エクスペリエンス','ekusuperiensu',['株式会社エクスペリエンス'],'同じ会社'),('コナミデジタルエンタテインメント','konamidejitaruentateinmento',['株式会社コナミデジタルエンタテインメント'],'同じ会社'),('セガ','sega',['株式会社セガ'],'同じ会社'),
('バンダイ','bandai',['株式会社バンダイ'],'同じ会社'),('東映アニメーション','toueianimeshonkabushikigaisha',['東映アニメーション株式会社'],'同じ会社'),('水木プロダクション','mizukipurodakushon',['水木プロ'],'同じ会社')]
p=S('author-keys.json'); K=json.loads(R(p)); K0=dict(K); U=json.loads(R(S('url-moves.json'))); pg=collections.defaultdict(set); kn=collections.defaultdict(set)
for f,d in N.items():
    for x in('authors','original_authors'):
        for a in d.get(x) or []:
            pg[a['name']].add(f[:-4]); 
            if a.get('kana'): kn[a['name']].add(a['kana'])
TV=S('author-name-variants.tsv'); s,nl=tail(TV); assert '\nくら・りっさ\t' not in s; s+='# ── 2026-12-27 ユーザ Go「まず2と3終わらせて。」= 同じ人の頁が2つに割れていた組と、公開前に見つけた同じ型。根拠 = 国会図書館の作者見出し・本の作者欄・ウィキペディア'+nl
mv=[]; yo={}
for kind,GR in (('A',A),('C',C)):
    for c,keep,vs,why in GR:
        assert c not in KR.name_variants(),c
        for v in vs:
            assert v in pg and v in K,(v,); assert v not in KR.name_variants(); s+=f'{v}\t{c}\t{why}{nl}'
        g=[c]+vs; ad={n:K[n] for n in g if n in K}; assert keep in ad.values(),(c,keep,ad)
        pubad={O[n] for n in g if n in O}; assert (keep in pubad) or not pubad,(c,keep,pubad); 
        for n in g:
            if n in O: assert O[n]==K[n],(n,O[n],K[n])
        if kind=='A': assert len(pubad)==len(g),(c,pubad)
        else: assert len(pubad)<=1,(c,pubad)
        ow=[n for n in ad if ad[n]==keep][0]
        if ow!=c:
            if c in K: K[ow]=K[c]
            else: K.pop(ow)
            K[c]=keep
        for n in vs:
            if n in K and n not in O: K.pop(n)          # まだ公開していない書かれ方 = 台帳に要らない
            elif n in K and K[n] not in pubad: K.pop(n) # 名前の側を入れ替えた結果、公開前のアドレスになった物も要らない
        for a in sorted(pubad-{keep}): assert '/author/'+a not in U; U['/author/'+a]='/author/'+keep; mv.append((a,keep))
        log('author-overrides-changelog.jsonl',op='author-name-merge',name=c,address=keep,variants={n:ad.get(n) for n in vs},moved=sorted(pubad-{keep}),pages=sorted(set().union(*(pg[n] for n in vs))),evidence=why)
        for n in g: touch|=pg[n]
        st[kind+' 組']+=1; st[kind+' 名前が変わる頁']+=len(set().union(*(pg[n] for n in vs)))
        ys={re.sub(r'[\s・]','',KR.h2k(y)) for n in g for y in kn[n]}; tb=KR.yomi_table().get(re.sub(r'\s','',c)); yo[c]=(ys,tb)
out[TV]=s
vals=[v for v in K.values()]; dup=[v for v,n in collections.Counter(vals).items() if n>1]; assert not dup,dup
lost=set(O.values())-set(K.values()); assert not lost,('公開済みのアドレスが台帳から消えた',lost)
out[p]=json.dumps(dict(sorted(K.items())),ensure_ascii=False,indent=0)+'\n'; out[S('url-moves.json')]=json.dumps(U,ensure_ascii=False,indent=1)+'\n'
YN={}
for c,(ys,tb) in yo.items():
    if len(ys)==1 and tb and KR._cmp(tb)==KR._cmp(next(iter(ys))): continue
    if len(ys)==1 and not tb: YN[c]=next(iter(ys)); continue
    print('  よみを見る',c,ys,'表',tb)
YF={'ダイナミックプロ':'ダイナミックプロ','SOW':'ソウ','JET':'ジェット'}
print('よみを足す',YN); print(dict(st)); print('転送',len(mv),mv); print('作り直す頁',len(touch),'なくす頁',len(DROP)+1); print({k:len(v) for k,v in logs.items()})
p=S('author-yomi.yml'); y=R(p); nl='\r\n' if '\r\n' in y[:3000] else '\n'
for k,v in {**YN,**YF}.items():
    m=re.search(r'^  ["\']?'+re.escape(k)+r'["\']?: *(\S.*?)\r?$',y,re.M)
    if m:
        if m[1]==v: continue
        y=y[:m.start()]+f'  {k}: {v}'+('\r' if m[0].endswith('\r') else '')+y[m.end():]; print('  よみを直す',k,m[1],'→',v)
    else: y=y.rstrip('\r\n')+nl+f'  {q(k)}: {v}'+nl
    log('author-yomi-changelog.jsonl',op='author-yomi',name=k,before=m and m[1],after=v,evidence='同じ作者にまとめた名前のよみ')
out[p]=y
for f,t in out.items():
    o=R(f)
    if '\r\n' in o[:20000] and '\r\n' not in t[:20000]: out[f]=t=t.replace('\n','\r\n')
    if f.endswith('.json'): json.loads(t)
    elif f.endswith('.yml'): assert L(t),f
    print('  ',f,len(t)-len(o))
if GO:
    for f in list(out)+list(logs):
        b=B+f.replace('/','__'); assert not os.path.exists(b),b
        shutil.copy2(f,b)
    os.makedirs('.cache/fix1227/v2bak7',exist_ok=True)
    for x in touch|set(DROP)|{'moegi-sensation-2009'}: shutil.copy2(f'data/manga.v2/{x}.yml','.cache/fix1227/v2bak7/')
    for f,t in out.items(): io.open(f,'w',encoding='utf-8',newline='').write(t)
    for f,l in logs.items(): io.open(f,'a',encoding='utf-8',newline='\n').write(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in l))
    io.open('.cache/fix1227/only10.txt','w',encoding='utf-8',newline='\n').write('\n'.join(sorted(touch))+'\n'); io.open('.cache/fix1227/drops10.txt','w',encoding='utf-8').write(','.join(sorted(set(DROP)|{'moegi-sensation-2009'}))); print('書いた')
