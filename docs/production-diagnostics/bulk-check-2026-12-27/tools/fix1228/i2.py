# 版が混ざっていた頁・レーベルと一緒に中身も直す頁(1件ずつ確かめた物)
import json,shutil,os,re
S='data/seeds/'; B='.cache/fix1228/bak4/'; os.makedirs(B,exist_ok=True)
for f in ['edition-overrides.json','isbn-fill.json','volume-exclude.yml','extra-editions.yml','cover-override.jsonl','catch-ja.json','synopsis-slug-ja.json','volume-desc-ja.jsonl','edition-fix-changelog.jsonl']:
    if not os.path.exists(B+f): shutil.copy2(S+f,B+f)
GO='ユーザ Go「直して、残作業12もやって」(2026-12-28)'; AT='2026-12-28'
def rj(f):
    t=open(S+f,encoding='utf-8').read(); o=json.loads(t)
    for ind in (2,1,None,0):
        for nl in ('\n',''):
            for sep in (None,(',',':')):
                if json.dumps(o,ensure_ascii=False,indent=ind,separators=sep)+nl==t: return o,(ind,nl,sep)
    raise SystemExit('書き方が再現できない '+f)
def wj(f,o,k): open(S+f,'w',encoding='utf-8',newline='\n').write(json.dumps(o,ensure_ascii=False,indent=k[0],separators=k[2])+k[1])
log=[]
def lg(op,slug,before,after,why): log.append({'op':op,'slug':slug,'before':before,'after':after,'why':why,'go':GO,'at':AT,'backup':'.cache/fix1228/bak4','reversible':True})
O,ko=rj('edition-overrides.json')
def ed(slug,ei,**kw):
    e=O[slug]['editions'][ei]; b={k:e.get(k) for k in kw}; e.update(kw); return b
b=ed('shina-dark',0,label='通常版',imprint='電撃コミックス',publisher='アスキー・メディアワークス'); lg('edition-label',  'shina-dark',b,'電撃コミックス / アスキー・メディアワークス','楽天の棚の名前と番号の出版者')
b=ed('greed-packet-unlimited',0,label='通常版',imprint='電撃コミックス',publisher='アスキー・メディアワークス'); lg('edition-label','greed-packet-unlimited',b,'電撃コミックス / アスキー・メディアワークス','楽天の棚の名前と番号の出版者')
b=ed('kamuidendainibu',0,label='ゴールデン・コミックス',imprint='ゴールデン・コミックス'); lg('edition-label','kamuidendainibu',b,'ゴールデン・コミックス','楽天・国会図書館')
b=ed('kamuidendainibu',1,type='wideban',label='ビッグコミックスワイド',imprint='ビッグコミックスワイド'); lg('edition-label','kamuidendainibu',b,'ビッグコミックスワイド(1999・10巻)','楽天・国会図書館とも文庫ではない')
k=O['kozame-kaikyou']; lg('edition-label','kozame-kaikyou',json.loads(json.dumps(k['editions'])),'1989=戦場ロマン・シリーズ / 1996=文庫版(秋田文庫) / 2006は外す','2006年の本は秋田トップコミックス(コンビニ版=載せない)。1996年の本が秋田文庫')
k['editions'][0]['imprint']='戦場ロマン・シリーズ'; k['editions'][1].update(type='bunkobon',label='文庫版',imprint='秋田文庫'); k['editions']=k['editions'][:2]
g=O['genji-monogatari-masaki-1983']; lg('edition-add','genji-monogatari-masaki-1983',json.loads(json.dumps(g['editions'])),'2001年の版を足す','別の人の頁(genji-monogatari-2023)の1巻に入っていた赤塚不二夫の本(国会図書館の作者=赤塚不二夫)')
g['editions'][0]['imprint']='赤塚不二夫のまんが古典入門'
g['editions'].append({'imprint':'赤塚不二夫の古典入門','label':'赤塚不二夫の古典入門(2001)','publisher':'学習研究社','type':'shinsoban','volumes':[{'asin':None,'cover_url':None,'isbn13':'9784054014398','number':1,'release_date':'2001-07-05'}]})
assert 'genji-monogatari-2023' not in O and 'waga-seishun-no-arcadia' not in O and 'gomiyashiki-to-toipuudoru-to-watashi' not in O
O['genji-monogatari-2023']={'authors':[{'name':'Teamバンミカス','role':'artist'}],'original_authors':[{'name':'紫式部','role':'writer'}],'subtitle':'','editions':[{'imprint':'まんがで読破ジュニア','label':'通常版','publisher':'Gakken','type':'standard','volumes':[{'asin':None,'cover_url':None,'isbn13':'9784052058622','number':1,'release_date':'2023-12-07'}]}],'year_started':2023,'year_ended':2023}
lg('page-fix','genji-monogatari-2023','1巻=赤塚不二夫の2001年の本・副題「愛と罪と」(森猫まりりの別の作品)・作者「紫式部平安中期」','まんがで読破ジュニア『源氏物語』1冊・原作 紫式部・漫画 Teamバンミカス','国会図書館・楽天')
O['waga-seishun-no-arcadia']={'editions':[{'imprint':'少年サンデーコミックス','label':'通常版','publisher':'小学館','type':'standard','volumes':[{'asin':None,'cover_url':None,'isbn13':'9784091200549','number':1,'release_date':'1976-08-15'}]}],'year_started':1976,'year_ended':1976}
lg('page-fix','waga-seishun-no-arcadia','講談社アニメKC(映画の絵を並べた本)1・2巻が、1976年の本の日付で入っていた','小学館 少年サンデーコミックス 1冊(9784091200549)','楽天・Wikipedia(戦場まんがシリーズ4巻)。アニメの絵を並べた本は載せない')
O['gomiyashiki-to-toipuudoru-to-watashi']={'subtitle':''}; lg('page-fix','gomiyashiki-to-toipuudoru-to-watashi','1巻=2019年の別の話「#港区会デビュー」・副題も同じ','1巻=2024年の1巻(元の話と続きの話)・2019年の本は自分のタブ','楽天の紹介文')
wj('edition-overrides.json',O,ko)
F,kf=rj('isbn-fill.json'); lg('isbn-fill-remove','waga-seishun-no-arcadia',F.pop('waga-seishun-no-arcadia'),None,'映画の絵を並べた本の番号だった'); wj('isbn-fill.json',F,kf)
SC=[(1,'9784063142150','1999-07-22'),(2,'9784063142167','1999-07-22'),(3,'9784063142204','1999-09-22'),(4,'9784063142211','1999-09-22'),(5,'9784063142242','1999-11-22'),(6,'9784063142259','1999-11-22'),(7,'9784063142310','2000-01-21'),(8,'9784063142327','2000-01-21'),(9,'9784063142365','2000-03-23'),(10,'9784063142372','2000-03-23'),(11,'9784063142433','2000-05-24')]
EX=[('uchuu-kazoku-carlvinson',i,'後の版(SC完全版)の番号。通常版は元の版(少年キャプテンコミックス 全13巻)に戻し、後の版は自分のタブへ') for _,i,_ in SC]
EX+=[('uchuu-kazoku-carlvinson','9784063211139','アフタヌーンで描き直した別の『宇宙家族カールビンソン』の1巻(Wikipedia)。少年キャプテン版の巻ではない')]
EX+=[('tetsuwan-birdy','9784091248213','旧版(1985〜88年・全1巻)。リメイク版の1巻ではない = 自分のタブへ(Wikipedia)'),('tetsuwan-birdy','9784091248411','OVAのフィルムコミック(載せない)'),('tetsuwan-birdy','9784091248428','OVAのフィルムコミック(載せない)。リメイク版の2巻の所に入っていた')]
EX+=[('ookami-jingisukan','9784062042871','講談社スーパー文庫(1冊本)。講談社漫画文庫 全3巻の1巻ではない = 自分のタブへ')]
EX+=[('jientoruman','9784796205429','スコラ漫画文庫の2巻。MF文庫 全3巻の2巻の所に入っていた(スコラ漫画文庫は2巻まで)')]
EX+=[('gomiyashiki-to-toipuudoru-to-watashi','9784098705801','2019年の別の話「#港区会デビュー」。1巻ではない = 自分のタブへ')]
EX+=[('uchuusenkanyamato','9784253189194','秋田トップコミックス(コンビニ版=載せない)。3巻の所に入っていた')]
with open(S+'volume-exclude.yml','a',encoding='utf-8',newline='\n') as w:
    for s,i,r in EX: w.write(f"- slug: {s}\n  isbn13: '{i}'\n  reason: \"{r}。{GO}\"\n  at: '{AT}'\n"); lg('volume-exclude',s,i,None,r)
XE=[('uchuu-kazoku-carlvinson','アフタヌーンKC','SC完全版(1999–2000)','講談社','kanzenban',SC),('tetsuwan-birdy','少年サンデーブックス','旧版(1996)','小学館','standard',[(1,'9784091248213','1996-07-18')]),('ookami-jingisukan','SUPER文庫','SUPER文庫(1989)','講談社','bunkobon',[(1,'9784062042871','1989-04-05')]),('gomiyashiki-to-toipuudoru-to-watashi','フラワーコミックススペシャル','#港区会デビュー(2019)','小学館','standard',[(1,'9784098705801','2019-06-26')])]
import yaml
cur=yaml.safe_load(open(S+'extra-editions.yml',encoding='utf-8').read()); root=cur.get('editions') if isinstance(cur.get('editions'),dict) else None
print('extra-editions の形',list(cur)[:3],len(root or cur))
for s,*_ in XE: assert s not in (root or cur),s
with open(S+'extra-editions.yml','a',encoding='utf-8',newline='\n') as w:
    for s,im,lb,pb,ty,V in XE:
        w.write(f'  "{s}":\n  - imprint: "{im}"\n    label: "{lb}"\n    publisher: {pb}\n    type: {ty}\n    volumes:\n'+''.join(f"    - isbn13: '{i}'\n      number: {n}\n      release_date: '{d}'\n" for n,i,d in V)+f'    note: "{AT}: 通常版の巻に混ざっていた別の版を自分のタブへ(楽天・国会図書館・Wikipedia で確認)。{GO}"\n'); lg('extra-edition',s,None,lb+f' {len(V)}巻','混ざっていた別の版を自分のタブへ')
with open(S+'cover-override.jsonl','a',encoding='utf-8',newline='\n') as w:
    for i,u,s in [('9784054014398','https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/0540/05401439.jpg?_ex=300x300','genji-monogatari-masaki-1983'),('9784052058622','https://thumbnail.image.rakuten.co.jp/@0_mall/book/cabinet/8622/9784052058622_1_2.jpg?_ex=300x300','genji-monogatari-2023')]:
        w.write(json.dumps({'isbn13':i,'cover_url':u,'slug':s,'number':1,'reason':'楽天に絵が在るのに種に無かった','at':AT},ensure_ascii=False)+'\n')
g='gomiyashiki-to-toipuudoru-to-watashi'
C,kc=rj('catch-ja.json'); b=C[g]; C[g]='ずっとキラキラしていたい。SNS映えする毎日を送る明日香の部屋は、本当はゴミ屋敷だった。'; wj('catch-ja.json',C,kc); lg('catch',g,b,C[g],'1巻が替わったので、1巻の紹介文に合わせる')
Y,ky=rj('synopsis-slug-ja.json'); b=Y[g]; Y[g]='ブランド品にエステ、素敵なレストラン、そして愛犬のトイプードル。SNS映えする毎日を送るアラサー女子・明日香だが、本当の部屋はゴミ屋敷と化し、後輩からはイタイおばさんだと噂されていた。誰よりも、いつまでもキラキラしていたいだけなのに、現実の毎日は少しずつほころんでいく。'; wj('synopsis-slug-ja.json',Y,ky); lg('synopsis',g,b,Y[g],'同じ')
with open(S+'volume-desc-ja.jsonl','a',encoding='utf-8',newline='\n') as w: w.write(json.dumps({'isbn13':'9784098630608','slug':g,'vol':1,'desc':'ブランド品、エステに素敵なレストラン、そして愛犬のトイプードル。SNS映えする毎日を送るキラキラアラサー女子・明日香。しかし実際の部屋はゴミ屋敷と化し、後輩からはイタイおばさんだと噂されていた。誰よりも、いつまでも、キラキラしていたいだけなのに。元の話と、その続きの話「#ラブと癒やしとホントの私」を収録。','at':AT},ensure_ascii=False)+'\n')
with open(S+'edition-fix-changelog.jsonl','a',encoding='utf-8',newline='\n') as w:
    for l in log: w.write(json.dumps(l,ensure_ascii=False)+'\n')
print('記録',len(log))
