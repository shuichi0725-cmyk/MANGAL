import csv,json,re,yaml,collections,sys
sys.path.insert(0,'scripts')
i=json.load(open('data/manga-list-index.json',encoding='utf-8')); f=i['f']; I={r[0]:dict(zip(f,r)) for r in i['d']}
K=dict(zip('アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ','a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa o n ga gi gu ge go za ji zu ze zo da ji zu de do ba bi bu be bo pa pi pu pe po vu'.split()))
def rom(k):
    o='';n=0
    while n<len(k):
        c=k[n]; nx=k[n+1] if n+1<len(k) else ''
        if c=='ッ':
            m=rom(k[n+1:n+3]) if nx else ''
            o+=(('t' if m.startswith('ch') else m[0]) if m and m[0] not in 'aiueon' else ''); n+=1; continue
        if c=='ー': o+=o[-1:] ; n+=1; continue
        r=K.get(c)
        if nx in 'ャュョ' and nx and r and r.endswith('i'):
            v={'ャ':'a','ュ':'u','ョ':'o'}[nx]; o+=(r[:-1] if r[:-1] in('sh','ch','j') else r[:-1]+'y')+v; n+=2; continue
        if nx in 'ァィゥェォ' and nx and r:
            v='aiueo'['ァィゥェォ'.index(nx)]; b={'フ':'f','ヴ':'v','ウ':'w','チ':'ch','シ':'sh','ジ':'j','ツ':'ts','テ':'t','デ':'d'}.get(c,r[:-1]); o+=b+v; n+=2; continue
        o+= r if r else (c.lower() if re.match('[A-Za-z0-9]',c) else ''); n+=1
    return o
nz=lambda s:re.sub(r'(.)\1+',r'\1',s.replace('-','').replace('wa','ha').replace('wo','o').replace('oh','o')).replace('ou','o')
A=set(re.findall(r'(?m)^"?([^\s:"]+)"?:',open('data/slug-aliases.yml',encoding='utf-8').read()))
import difflib
out=[]
for r in csv.DictReader(open('docs/production-diagnostics/slug-dict-bug-pages.tsv',encoding='utf-8'),delimiter='\t'):
    s,c=r['public_slug'],r['corrected_slug']; x=I.get(s)
    if not x: out.append((s,c,'頁なし','',0,0,0)); continue
    k=rom(x['title_kana'] or ''); q=lambda a:round(difflib.SequenceMatcher(None,nz(a),nz(k)).ratio(),3)
    clash='衝突' if c in I and c!=s else ('alias' if c in A else '')
    out.append((s,c,x['title'],x['title_kana'],q(s),q(c),clash))
json.dump(out,open('.cache/slugchk.json','w',encoding='utf-8'),ensure_ascii=False)
n=collections.Counter()
for s,c,t,k,a,b,z in out:
    n['頁なし' if t=='頁なし' else '新が良い' if b>a else '同じ' if a==b else '旧が良い',b==1.0,z]+=1
for k,v in n.most_common(): print(k,v)
