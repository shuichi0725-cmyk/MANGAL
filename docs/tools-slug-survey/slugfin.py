import re,json,csv,collections
src=open('.cache/slugext.py',encoding='utf-8').read().split("base={}")[0]; exec(src)
O=json.load(open('.cache/slugext.json',encoding='utf-8')); RS={o[1]:o for o in json.load(open('.cache/slugres.json',encoding='utf-8'))}
alias={}
for m in re.finditer(r'(?m)^"?([^\s:"#]+)"?: *"?([^\s"]+)',open('data/slug-aliases.yml',encoding='utf-8').read()): alias[m[1]]=m[2]
D={}
def put(s,new,ty,basis,ndl): D[s]=dict(slug=s,new=new,type=ty,basis=basis,title=I[s]['title'],kana=I[s]['title_kana'],ndl=ndl,vols=I[s]['total_volumes'])
KEEPTOK=[('arasaa','arasa'),('otomegee','otomege'),('otogee','otoge'),('juubee','juubei'),('kanbee','kanbei'),('chiyan','chan'),('aara','ara'),('bentoraa','bentora'),('deesu','desu')]
keep=[];kana=[];pend=[]
fixN={'futon':0}
for o in O:
    s,c,t,N=o['slug'],o['new'],o['title'],o['ndl']; w=o['why']
    c=re.sub(r'desuga-ga(?![a-z])','desu-ga',c)
    for a,b in KEEPTOK:
        if re.search('(?<![a-z])'+b+'(?![a-z])',s): c=re.sub('(?<![a-z])'+a+'(?![a-z])',b,c)
    if 'ガンダム' in t or 'ルパン三世' in t: keep.append((s,t,'公式の英字')); continue
    if 'ヲ' in t: c=re.sub('otaku','wotaku',c).replace('nanao','nanawo') if ('wotaku' in s or 'nanawo' in s) else c
    main=re.split(':',N)[0] if N else ''
    if c==s: keep.append((s,t,'今の綴りが慣行どおり')); continue
    # NDLが旧を支持(副題を除いて比較)
    if main and R(nz(s),nk(main))>R(nz(c),nk(main))+1e-9 and len(nk(main))>=.8*len(nk(o['kana'])) and nz(s).replace('tsu','')!=nz(c).replace('tsu','') and not re.search('センシ|イッショ|サンチ|∞',o['kana']+t):
        kana.append((s,t,o['kana'],main)); continue
    if '追加' in w: pass
    if re.search('ヒメミコ|ウラデカ|フンドシデカ',main) or s in('ura-deka','fundoshi-deka-ken-chan-to-chako-chan','asuka-no-joou','ryuu-ga-mau'): kana.append((s,t,o['kana'],main or '楽天')); continue
    put(s,c,w.lstrip('+') if w!='一覧' else '一覧',('NDL' if o['v']=='NDL新' or (main and nk(main)==nk(o['kana'])) else '頁の読み'),N)
# 追加の型
X=[('人形=doll','人形|にんぎょう',r'(?<![a-z])doll(?![a-z])','ningyou','ニンギョウ'),('きせかえ=bisque','きせかえ|着せ替え|着せかえ',r'(?<![a-z])bisque(?![a-z])','kisekae','キセカエ'),('慶次=deka','慶次',r'(?<![a-z])deka(?![a-z])','keiji','ケイジ'),
('魔人/魔神=mazin','魔人|魔神',r'(?<![a-z])mazin(?![a-z])','majin','マジン'),('鬼道/鬼堂=mobile','鬼道|鬼堂',r'(?<![a-z])mobile(?![a-z])','kidou','キドウ')]
for s,r in I.items():
    if s in D or 'マジンガー' in r['title'] or 'Dマジン' in r['title']: continue
    c=s;ty=''
    for n,tr,a,b,kk in X:
        if re.search(tr,r['title']) and kk in (r['title_kana'] or '') and re.search(a,c): c=re.sub(a,b,c); ty+=n
    m=re.search(r'([a-z]*)tsu-(chan|kun|san|ko)(?![a-z])',c)
    if m and re.search(r'[っッ](ちゃん|チャン|くん|クン|君|さん|サン)',r['title']) and not re.search('ツ'+{'chan':'チャン','kun':'クン','san':'サン','ko':'コ'}[m[2]],r['title_kana'] or ''):
        c=c.replace(m[0],m[1]+{'chan':'cchan','kun':'kkun','san':'ssan','ko':'kko'}[m[2]]); ty+='っちゃん・っくん=tsu'
    if c!=s and nz(c)!=nz(s): put(s,c,ty,'頁の読み','')
new=collections.Counter(d['new'] for d in D.values())
for s,d in D.items():
    d['clash']= '同名' if (d['new'] in I and d['new'] not in D) or new[d['new']]>1 or d['new'] in('e','u','me','etsu') else ''
    d['back']='昔のURLに戻る' if alias.get(d['new'])==s else ('別頁の転送元' if d['new'] in alias else '')
B=json.load(open('.cache/slugres2.json',encoding='utf-8'))[0]
ind=[o for o in B if o[1] not in D and o[0]=='slug疑い' and not re.search('bocchi|docchi|kocchi|chicchai|cchi|iu|teii',o[1])]
junk=[o for o in B if o[1] not in D and o[0]=='裏なし']; mis=[o for o in RS.values() if o[0]=='頁の読み疑い']
for a,b in(('meikai-doll-levi-doll','meikai-ningyou-levi-doll'),):
    if a in D: D[a]['new']=b
print('改名候補',len(D),collections.Counter(d['basis'] for d in D.values()),'同名',sum(d['clash']!='' for d in D.values()),collections.Counter(d['back'] for d in D.values()))
print('据置',len(keep),'フリガナ側の誤り',len(kana),'個別読み違い',len(ind),'裏なし',len(junk),'頁読み疑い',len(mis))
for k in kana: print('  KANA',*k,sep=' | ')
for d in D.values():
    if d['clash'] or d['type'].startswith(('人形','きせ','慶','魔','鬼')) : print('  ',d['title'][:24],d['slug'],'>',d['new'],d['clash'],d['type'][:10])
v=collections.Counter()
for d in D.values(): v['1巻' if (d['vols'] or 0)<=1 else '2-9' if d['vols']<10 else '10+']+=1
print(v); print('10+ ',[(d['title'][:18],d['slug'][:40],d['new'][:40]) for d in sorted(D.values(),key=lambda d:-(d['vols'] or 0))[:25]])
json.dump(dict(D=list(D.values()),keep=keep,kana=kana,ind=ind,junk=junk,mis=mis),open('.cache/slugfin.json','w',encoding='utf-8'),ensure_ascii=False)

import csv as C
with open('docs/production-diagnostics/slug-rename-plan-20261224.tsv','w',encoding='utf-8',newline='') as f:
    w=C.writer(f,delimiter='\t',lineterminator='\n'); w.writerow('public_slug new_slug title title_kana ndl_kana type basis volumes clash alias_note'.split())
    for d in sorted(D.values(),key=lambda d:(d['type'],d['slug'])): w.writerow([d['slug'],d['new'],d['title'],d['kana'],d['ndl'],d['type'],d['basis'],d['vols'],d['clash'],d['back']])
with open('docs/production-diagnostics/slug-survey-others-20261224.tsv','w',encoding='utf-8',newline='') as f:
    w=C.writer(f,delimiter='\t',lineterminator='\n'); w.writerow('class public_slug title title_kana ndl_kana note'.split())
    for k in kana: w.writerow(['フリガナが誤り(URLは正しい)',*k,''])
    for o in mis: w.writerow(['フリガナが疑わしい',o[1],o[2],o[3],o[4],''])
    for o in ind: w.writerow(['個別の読み違い疑い',o[1],o[2],o[3],o[4],o[5]])
    for o in junk: w.writerow(['フリガナが別物の疑い(裏付けなし)',o[1],o[2],o[3],o[4],o[5]])
    for k in keep: w.writerow(['据え置き',k[0],k[1],'','',k[2]])
