import json,shutil,os
S='data/seeds/'; B='.cache/fix1228/bak4/'
for f in ['volumes-supplement.yml','series-merge.yml','release-date-override.jsonl']:
    if not os.path.exists(B+f): shutil.copy2(S+f,B+f)
GO='ユーザ Go「直して、残作業12もやって」(2026-12-28)'; AT='2026-12-28'; log=[]
def rj(f):
    t=open(S+f,encoding='utf-8').read(); o=json.loads(t)
    for ind in (2,1,None,0):
        for nl in ('\n',''):
            for sep in (None,(',',':')):
                if json.dumps(o,ensure_ascii=False,indent=ind,separators=sep)+nl==t: return o,(ind,nl,sep)
    raise SystemExit('書き方が再現できない '+f)
def wj(f,o,k): open(S+f,'w',encoding='utf-8',newline='\n').write(json.dumps(o,ensure_ascii=False,indent=k[0],separators=k[2])+k[1])
def lg(op,slug,before,after,why): log.append({'op':op,'slug':slug,'before':before,'after':after,'why':why,'go':GO,'at':AT,'backup':'.cache/fix1228/bak4','reversible':True})
V=lambda *r:[{'asin':None,'cover_url':None,'isbn13':i,'number':n,'release_date':d} for n,i,d in r]
E=lambda ty,lb,im,pb,v:{'imprint':im,'label':lb,'publisher':pb,'type':ty,'volumes':v}
O,ko=rj('edition-overrides.json')
N={
'onii-sama-e':dict(editions=[E('standard','通常版','マーガレットコミックス','集英社',V((1,None,'1975-08-20'),(2,None,'1975-09-20'),(3,None,'1975-10-20'))),
  E('aizoban','愛蔵版','','中央公論社',V((1,'9784120018022','1989-05-20'))),E('bunkobon','文庫版','中公文庫コミック版','中央公論新社',V((1,'9784122040335','2002-05-25'),(2,'9784122040489','2002-06-25'))),
  E('shinsoban','フェアベルコミックス(2006)','フェアベルコミックス','フェアベル',V((1,'9784902026283','2006-10-05'),(2,'9784902026306','2006-10-05')))],year_started=1975,year_ended=1975),
'shigatsukaidan':dict(editions=[E('standard','通常版','GLコミックス','主婦の友社',V((1,None,'1981-05-01'))),E('shinsoban','大島弓子選集(1986)','大島弓子選集','朝日ソノラマ',V((1,'9784257900726','1986-01-31'))),
  E('shinsoban','ストロベリー・シリーズ(1987)','サンコミックス・ストロベリー・シリーズ','朝日ソノラマ',V((1,'9784257918882','1987-09-30'))),E('bunkobon','文庫版','白泉社文庫','白泉社',V((1,'9784592883562','1999-03')))],year_started=1981,year_ended=1981),
'iraka-no-nami':dict(editions=[E('standard','通常版','マーガレット・コミックス','集英社',V((1,None,'1979-03'),(2,None,'1979-04'),(3,None,'1979-04'),(4,None,'1980-01'),(5,None,'1980-02'),(6,None,'1980-03'),(7,None,'1980-04-30'),(8,None,'1980-12-25'),(9,None,'1981-01'),(10,None,'1981-02-28'))),
  E('shinsoban','KCスペシャル(1984–1985)','KCスペシャル','講談社',V((1,'9784061010864','1984-09-06'),(2,'9784061010871','1984-10-06'),(3,'9784061010888','1984-11-06'),(4,'9784061010895','1984-12-06'),(5,'9784061010901','1985-01-10'))),
  E('bunkobon','文庫版','集英社文庫 コミック版','集英社',V((1,'9784086176330','2000-10'),(2,'9784086176347','2000-10'),(3,'9784086176354','2000-12'),(4,'9784086176361','2000-12'),(5,'9784086176378','2000-12')))],year_started=1979,year_ended=1981),
'cross-2002':dict(editions=[E('standard','通常版','ヤングコミックコミックス','少年画報社',V((1,'9784785921590','2002-01'),(2,'9784785922467','2002-10'),(3,'9784785923099','2003-05')))],year_started=2002,year_ended=2003),
}
W={'onii-sama-e':('1〜3巻にテレビアニメの絵の本(中公コミック・スーリ アニメ版)の番号が元の版の日付で入っていた','元の版=集英社 全3巻(1975・番号の記録なし)。愛蔵版・文庫版に2006年のフェアベル版を足す','Wikipedia の書誌・国会図書館(アニメ制作=手塚プロダクション)。アニメの絵を並べた本は載せない'),
'shigatsukaidan':('通常版=大島弓子選集8巻+中身のない2巻・レーベルだけ元の版(GLコミックス)','元の版=主婦の友社 1981年5月。選集(1986)・ストロベリー・シリーズ(1987)・白泉社文庫は自分のタブ','Wikipedia の単行本の一覧・楽天'),
'iraka-no-nami':('1〜5巻が講談社の出し直し(KCスペシャル)・6〜10巻が元の版','元の版=集英社 全10巻(1979〜81・番号の記録なし)。KCスペシャル全5巻・文庫全5巻は自分のタブ','Wikipedia の書誌・種2・楽天'),
'cross-2002':('1巻だけ1993年3月(別の社の本の日付)','2002年1月','楽天')}
for k,v in N.items():
    assert k not in O,k; O[k]=v; lg('page-fix',k,W[k][0],W[k][1],W[k][2])
wj('edition-overrides.json',O,ko)
F,kf=rj('isbn-fill.json')
for k in ['onii-sama-e','iraka-no-nami','cross-2002','pokkii-kun','tenshitachi-no-machi']: lg('isbn-fill-remove',k,F.pop(k),None,'元の版の日付のまま後の版(または正しい日付の分かる本)の番号を足していた')
wj('isbn-fill.json',F,kf)
S4=[('qid:Q11575167|name:ポッキーくん',1,'9784884753474','1981-11','Bamboo comics','竹書房','ポッキーくん（1）','pokkii-kun'),('qid:Q11575167|name:ポッキーくん',2,'9784884753481','1987-04-20','Bamboo comics','竹書房','ポッキーくん（2）','pokkii-kun'),('name:柴田あや子|name:天使たちの街',2,'9784088620909','1987-12-14','YOUコミックス','集英社','天使たちの街（2）','tenshitachi-no-machi')]
with open(S+'volumes-supplement.yml','a',encoding='utf-8',newline='\n') as w:
    for k,n,i,d,im,pb,t,sl in S4:
        w.write(f"- series_keys:\n  - \"{k}\"\n  number: {n}\n  isbn13: '{i}'\n  release_date: '{d}'\n  imprint: \"{im}\"\n  publisher: \"{pb}\"\n  edition_type: standard\n  title_display: \"{t}\"\n  source: rakuten\n  added_at: '{AT}'\n  note: \"{sl}: 番号の記録が無かった巻に、楽天の番号と発売日を入れる(前は再版の日付のままだった)。{GO}\"\n"); lg('volumes-supplement',sl,None,[n,i,d],'楽天')
with open(S+'series-merge.yml','a',encoding='utf-8',newline='\n') as w:
    w.write(f"- main: 天使たちの街\n  merge_keys:\n  - \"name:柴田あや子|name:天使たちの街\"\n  merge_edition_types: true\n  note: \"{AT}: 4巻だけ「デラックス版」のタブに分かれていた(楽天の棚は1〜4巻とも YOUコミックス)。{GO}\"\n"); lg('series-merge','tenshitachi-no-machi','4巻だけ別タブ','1〜4巻を1つのタブに','楽天')
with open(S+'release-date-override.jsonl','a',encoding='utf-8',newline='\n') as w:
    w.write(json.dumps({'isbn13':'9784575837995','date':'2010-08','slug':'onii-chan-control','vol':1,'reason':'フルカラー限定版(2011年10月)の日付が付いていた。楽天=2010年08月','at':AT},ensure_ascii=False)+'\n'); lg('release-date-override','onii-chan-control','2011-10','2010-08','楽天')
with open(S+'edition-fix-changelog.jsonl','a',encoding='utf-8',newline='\n') as w:
    for l in log: w.write(json.dumps(l,ensure_ascii=False)+'\n')
print('記録',len(log))
