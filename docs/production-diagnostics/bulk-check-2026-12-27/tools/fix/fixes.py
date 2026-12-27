# 手で決めた直し(理由つき)
import json,difflib,re,io,yaml
YOMI_FIX={}
YOMI_DEL={'HUILAMSI','FERC','ニル・アドミラリの天秤帝都幻惑綺譚','A・ゴロン'}
YOMI_NEW={'aozora':['アオゾラ','字'],'NHKプロジェクトX制作班':['エヌエイチケイプロジェクトエックスセイサクハン','字'],'赤見かるび':['アカミカルビ','字'],'鶴田あきら':['ツルタアキラ','字'],'高森朝雄':['タカモリアサオ','字'],'井上純一':['イノウエジュンイチ','字'],'吉成曜':['ヨシナリヨウ','字'],'久米みのる':['クメミノル','字'],'なかえよしを':['ナカエヨシオ','字'],'松竹':['ショウチク','字'],'葉山伸':['ハヤマシン','楽']}
ART_EX=[('9784331901267','画集「W」(三嶋くろね)の限定版。画集の頁には通常版(9784331901274)を出す 2026-12-27'),
        ('9784877245740','画集/混在元=都立魔法学園。『都立魔法学園入学案内』イラスト集(国会図書館)が通常版の1巻に座っていた 2026-12-27')]
EXTRA=['toritsu-mahou-gakuen','shabake-manga','papa-papa','piasu','ringo-takamochi']
a=lambda *n:[{'name':x,'role':'artist'} for x in n]
w=lambda *n:[{'name':x,'role':'writer'} for x in n]
def patch(P,K,F,D,N):
    K['ban-wa-nidome-ni-hanahiraku-taishou-omegaverse.yml']={'kana':'ツガイワニドメニハナヒラクタイショウカケルオメガバース','romaji':'tsugai wa nidome ni hanahiraku taishou kakeru omegabasu','why':'題のよみ(番=つがい)と助詞'}
    K['mobile-suit-gundam-seed-destiny-za-edge-dezaia.yml'].update(kana='キドウセンシガンダムシードデスティニージエッジデザイア',romaji='kidousenshi gandamu shido desuteini ji ejji dezaia')
    K['sakuranbo-deyuetsuto.yml'].update(kana='サクランボデュエット',romaji='sakuranbo duetto')
    for v in F.values():
        for k in('authors','original_authors','credits'):
            for x in v.get(k) or []: x['name']={'日車メレ：原作':'日車メレ','MatthewLoux':'Matthew Loux','GrayClaudia':'Claudia Gray'}.get(x['name'],x['name'])
    F['nagasaremono.yml']={'authors':a('甲良幹二郎'),'original_authors':w('葉山伸'),'credits':[],'ops':[('add-o','葉山伸','作','元の書誌<作>8巻+楽天')]}
    F['the-x-files.yml']={'authors':a('かきざき和美','板橋しゅうほう','井上宣','坂田靖子','望月三起也'),'original_authors':w('クリス・カーター'),'credits':[],'ops':[('add-a','かきざき和美・板橋しゅうほう・井上宣・坂田靖子','作画','元の書誌<作画>1・2巻')]}
    for f in('my-journey-to-japan.yml','star-wars-leia-joou-no-shiren.yml'):
        if f in F: continue
        p=P[f]; r={'MatthewLoux':'Matthew Loux','GrayClaudia':'Claudia Gray'}
        F[f]={k:[{'name':r.get(x['name'],x['name']),'role':x['role']} for x in p.get(k) or []] for k in('authors','original_authors','credits')}; F[f]['ops']=[('ren','姓名がつながっていた','','')]
def short(b,n):      # 前後の違う所だけ(前後6字つき)
    b=b or ''; A,B=[],[]
    for t,i,j,k,l in difflib.SequenceMatcher(None,b,n,autojunk=False).get_opcodes():
        if t!='equal': A.append(b[max(0,i-6):j+6]); B.append(n[max(0,k-6):l+6])
    return A[:8],B[:8]
RK={}
for l in io.open('.cache/fix1227/rk-cov.jsonl',encoding='utf-8'):
    d=json.loads(l); it=d.get('item') or {}; u=it.get('largeImageUrl') or it.get('mediumImageUrl') or ''
    if u and 'noimage' not in u: RK[str(d.get('isbn') or it.get('isbn'))]=u.split('?')[0]+'?_ex=300x300'
def vol(v): return {'number':v['number'],'asin':None,'isbn13':v['isbn'],'cover_url':RK.get(v['isbn']),'release_date':v['date']}
def volumes(W,P,py,eo,log,stat):
    for v in W:
        if v['route']=='seed4': continue
        f=v['stem']+'.yml'; eds=(py(f) if v['route']=='preorder' else eo[v['slug']])['editions']; e=eds[v['ei']]
        assert all(str(x.get('isbn13'))!=v['isbn'] and x['number']!=v['number'] for x in e['volumes']),v
        n=vol(v)
        if v['route']=='overrides': n={k:n[k] for k in sorted(n)}
        e['volumes'].append(n); e['volumes'].sort(key=lambda x:x['number']); stat['巻を足した '+v['route']]+=1
        log('preorder-page-fix-changelog.jsonl' if v['route']=='preorder' else 'edition-overrides-changelog.jsonl',op='volume-add',slug=v['slug'],before=None,after={'number':v['number'],'isbn13':v['isbn'],'release_date':v['date']},evidence=v['decision_why'],go='総点検の表(2026-12-27)・ユーザ Go「1なおす」')
PAPA=('Ωでありながらガテン系の会社を営むこーすけは、作家で主夫でもあるαの遥、そして二人の子ども・まりんと陽介との四人暮らし。Ωゆえの苦労や仕事、子育てに追われながらも、番の遥の惜しみない愛に支えられて、日々は笑いに満ちている。夫夫の暮らしを丁寧に綴るオメガバースのファミリー物語。',
      'ガテン系のΩと、主夫で作家のα。子ども二人と囲む食卓は今日もにぎやか。大変なことも二人なら笑い合える、夫夫と家族の毎日を描くオメガバース。')
def single(P,eo,ao,sj,ss,cj,log,stat,out,S,R,q):
    cov=lambda f:{v['isbn13']:v.get('cover_url') for e in P[f]['editions'] for v in e['volumes']}
    g='総点検の表(2026-12-27)・ユーザ Go「1なおす」'
    # 都立魔法学園: 1巻の所にイラスト集「入学案内」が座っていた。本当の1巻は 2003-08-28(国会図書館)
    c=cov('toritsu-mahou-gakuen.yml'); b=eo.get('toritsu-mahou-gakuen')
    eo['toritsu-mahou-gakuen']={'editions':[{'type':'standard','label':'通常版','publisher':'海王社','imprint':'Kaiohsha comics. Gush comics','volumes':[
        {'number':1,'asin':None,'isbn13':'9784877242879','cover_url':c['9784877245740'],'release_date':'2003-08-28'},{'number':2,'asin':None,'isbn13':'9784877244347','cover_url':c['9784877244347'],'release_date':'2005-12-28'}]}],
        'year_started':2003,'year_ended':2005,'note':'1巻の所に『都立魔法学園入学案内』(イラスト集 9784877245740)が入っていた。本当の1巻は 9784877242879 = 2003-08(国会図書館・元の書誌)。表紙は電子版1巻の絵'}
    log('edition-overrides-changelog.jsonl',op='wrong-book-fix',slug='toritsu-mahou-gakuen',before=b,after={'v1':'9784877242879'},go=g)
    # しゃばけ: 1巻だけが寄せ集めの『しゃばけ漫画』、2〜4巻は みもり『しゃばけ』(全4巻)
    c=cov('shabake-manga.yml'); b=eo.get('shabake-manga')
    eo['shabake-manga']={'title':'しゃばけ','title_kana':'シャバケ','title_romaji':'shabake','title_en':None,'authors':a('みもり'),'original_authors':w('畠中恵'),
        'editions':[{'type':'standard','label':'通常版','publisher':'新潮社','imprint':'バンチコミックス','volumes':[{'number':n,'asin':None,'isbn13':i,'cover_url':RK.get(i) or c.get(i),'release_date':d} for n,i,d in ((1,'9784107720634','2018-04-09'),(2,'9784107721983','2019-07-09'),(3,'9784107724038','2021-07-08'),(4,'9784107726087','2023-06-08'))]}],
        'year_started':2018,'year_ended':2023,'note':'1巻と文庫版の所に、何人もの作者の短編を集めた『しゃばけ漫画』が入っていた。2〜4巻は みもり『しゃばけ』(全4巻・原作 畠中恵)なので、その作品の頁にそろえた(楽天・国会図書館・AniList 115064)'}
    log('edition-overrides-changelog.jsonl',op='wrong-book-fix',slug='shabake-manga',before=b,after={'title':'しゃばけ','authors':['みもり'],'original_authors':['畠中恵'],'v1':'9784107720634'},go=g)
    # 別の作品のあらすじ
    b=(sj['148296'],cj.get('papa-papa')); sj['148296'],cj['papa-papa']=PAPA
    log('synopsis-name-fix-changelog.jsonl',op='wrong-synopsis-rewrite',slug='papa-papa',where='synopsis-ja:148296',before=list(b),after=list(PAPA),evidence='楽天の紹介文(別の作品の話が載っていた)',go=g)
    p=S('anilist-link-overrides.yml'); s=R(p); nl='\r\n' if '\r\n' in s[:5000] else '\n'
    s+=('' if s.endswith('\n') else nl)+f'  # 2026-12-27 同じ題の別の作者の読み切りに結び付いていた(総点検で見つけた物)。別の作品のあらすじ・ジャンルが載っていた{nl}'
    for sl,k,i,who in (('piasu','qid:Q11666180|name:ピアス',64871,'飯塚修子の作品に、井上雄彦の読み切り'),('ringo-takamochi','qid:Q11270850|name:リンゴ',199103,'たかもちげんの作品に、井上洋介の読み切り')):
        s+=f'  - {{key: {q(k)}, action: drop}}{nl}'; log('anilist-link-changelog.jsonl',op='drop',key=k,before=i,after=None,why=who+'が結び付いていた。'+g)
    out[p]=s; assert 'overrides' in yaml.load(s,Loader=yaml.CSafeLoader)
    if 'piasu' in cj: log('synopsis-name-fix-changelog.jsonl',op='wrong-catch-remove',slug='piasu',where='catch-ja:piasu',before=[cj['piasu']],after=[],go=g); del cj['piasu']
    # 都立魔法学園1巻の Kindle(同じ巻を別の ISBN で持っていた)
    p=S('kindle-asin.jsonl'); s=R(p); out[p]=s+('' if s.endswith('\n') else '\n')+json.dumps({'isbn13':'9784877242879','kindle_asin':'B00HQZFB2E','slug':'toritsu-mahou-gakuen','number':1,'grade':'B','source':'同じ1巻の番号を正しいISBNへ付け替え','at':'2026-12-27'},ensure_ascii=False)+'\n'
