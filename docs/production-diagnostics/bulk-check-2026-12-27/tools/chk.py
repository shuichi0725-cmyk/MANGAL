from base import *
import sqlite3
t0=time.time(); P=L('pages.pkl'); RK=L('rk.pkl'); ND=L('ndl.pkl')
def w(n,rows,head):
    with open(os.path.join(O,'out',n+'.tsv'),'w',encoding='utf-8',newline='') as f:
        f.write('\t'.join(head)+'\n')
        for r in rows: f.write('\t'.join(re.sub(r'[\t\r\n]+',' ',str(x)) for x in r)+'\n')
    print(f'{n}: {len(rows)}行 {time.time()-t0:.0f}s')
def big(s): return {s[i:i+2] for i in range(len(s)-1)} or {s}
def like(a,b):
    if not a or not b: return False
    if a==b: return True
    s,l=(a,b) if len(a)<=len(b) else (b,a)
    if len(s)>=2 and s in l: return True
    k=len(os.path.commonprefix([a,b]))
    if k>=4 or k>=max(2,len(s)*.6): return True
    A,B=big(a),big(b); return 2*len(A&B)/(len(A)+len(B))>=.45
KN=str.maketrans({'ヅ':'ズ','ヂ':'ジ','ハ':'ワ','ヘ':'エ','ヲ':'オ','ァ':'ア','ィ':'イ','ゥ':'ウ','ェ':'エ','ォ':'オ','ッ':'ツ','ャ':'ヤ','ュ':'ユ','ョ':'ヨ','ヮ':'ワ'})
def kn(s):
    s=unicodedata.normalize('NFKC',str(s or '')).upper(); s=''.join(chr(ord(c)+0x60) if 'ぁ'<=c<='ゖ' else c for c in s)
    s=re.sub('ヴ([ァィェォ])',lambda m:{'ァ':'バ','ィ':'ビ','ェ':'ベ','ォ':'ボ'}[m[1]],s).replace('ヴ','ブ')
    return re.sub('[^ア-ンA-Z0-9]','',s.translate(KN))
def alias():
    c=sqlite3.connect('file:../db-v2.sqlite?mode=ro',uri=True); g={}
    for n,a in c.execute("select name,alt_names from mangaka where alt_names is not null and alt_names<>''"):
        s={man(x) for x in [n,*a.split('|')] if man(x)}
        for x in s: g.setdefault(x,set()).update(s)
    return g
def title():
    MA=L('madb.pkl'); A=alias(); mix=[]; whole=[]; tot=0
    for f,d in P.items():
        N={nz(d['title']),nz(d['title']+(d.get('subtitle') or ''))}|{nz(x) for x in (d.get('synonyms') or [])}|{nz(x['name']) for x in d.get('other_names') or []}|{nz(x) for x in (d.get('alternative_titles') or {}).values() if isinstance(x,str)}
        N.discard(''); K=kn(d['title_kana']); pe={man(a['name']) for a in (d.get('authors') or [])+(d.get('original_authors') or [])+(d.get('credits') or [])}
        for x in list(pe): pe|=A.get(x,set())
        bad=[]; good=0; n=0
        for ei,e,v in vols(d):
            i=str(v.get('isbn13') or ''); r=RK.get(i); q=ND.get(i); m=MA.get(i); src=[]
            if r: src.append((any(like(x,y) for x in {nz(base(r[0])),nz(r[0]),nz(r[2]),nz(r[3])} if x for y in N) or like(kn(r[1]),K),'楽天:'+r[0]+('/'+r[2] if r[2] else '')))
            if q: src.append((any(like(x,y) for x in {nz(q[0]),*map(nz,q[2]),*map(nz,q[3]),*map(nz,q[4]),*map(nz,q[14])} if x for y in N) or like(kn(q[1]),K),'国会:'+q[0]+' '+' '.join(q[2])))
            if m: src.append((any(like(nz(x[2]),y) for x in m for y in N) or any(like(kn(x[3]),K) for x in m if x[3]),'元:'+m[0][2]))
            if not src: continue
            n+=1; tot+=1
            ot=[o for o,z in src if z[0]!='元']
            if (len(ot)==2 and not any(ot)) or (len(ot)==1 and len(src)==2 and not any(o for o,_ in src)):
                nm=(rknames(r) if r else set())|(ndlnames(q) if q else set()); sh=any(x in pe or any(x in y or y in x for y in pe if len(x)>2 and len(y)>2) for x in nm)
                bad.append((v['number'],i,e['label'],'作者は同じ' if sh else '作者も違う',' | '.join(s for _,s in src),'/'.join(r[5] if r else [])if False else (r[5] if r else ' '.join(q[6]))))
            else: good+=1
        if bad:
            row=lambda b:(d['slug'],d['title'],'・'.join(a['name'] for a in d.get('authors') or []),n,len(bad),*b)
            if good==0: whole.append(row(bad[0]))
            else: mix+= [row(b) for b in bad]
    H=['slug','題','作者','資料のある巻','違う巻','巻','ISBN','版','作者の一致','資料の題','資料の作者']
    w('題_頁ごと違う',whole,H); w('巻_別の本',mix,H); print('見た巻',tot,'頁ごと',collections.Counter(r[8] for r in whole),'混ざり 頁数',len({r[0] for r in mix}),collections.Counter(r[8] for r in mix),'作者も違う頁',len({r[0] for r in mix if r[8]=='作者も違う'}))
ROLE=r'(原作|原案|原著|漫画|まんが|マンガ|作画|劇画|著|作|画|絵|脚本|構成|編集|編著|編|監修|キャラクター原案|キャラクターデザイン|キャラクター|文|訳|翻訳|協力|企画|シナリオ|ストーリー|共著|イラスト|コミカライズ|コミック|解説|取材|ネーム|デザイン|原画|医療監修)'
def dcroles(q):
    out={}
    for x in q[6]:
        y=re.sub(r'[\[\]]','',x).strip(); m=re.search(r'\s+((?:'+ROLE+r'|[・,、/／]|ほか|他)+)\s*$',y); ro=m[1] if m else ''
        for z in re.split(r'[,，/／;；、]',y[:m.start()] if m else y):
            if man(z): out[man(z)]=ro
    return out
def author():
    A=alias(); RAW=json.load(open('../madb-isbn-creators-raw.json',encoding='utf-8')); extra=[]; miss=[]; role=[]; np=0
    for f,d in P.items():
        au=(d.get('authors') or []); oa=(d.get('original_authors') or []); cr=(d.get('credits') or []); pe={}
        for a in au+oa+cr:
            s={man(a['name'])}|A.get(man(a['name']),set()); pe[a['name']]=(s,kn(a.get('kana')),a.get('role'))
        allp=set().union(*[x[0] for x in pe.values()]) if pe else set(); allk={x[1] for x in pe.values() if len(x[1])>2}
        seen=set(); sk=set(); both=collections.Counter(); nb=0; ns=0; rl=collections.defaultdict(collections.Counter); ex={}
        for ei,e,v in vols(d):
            i=str(v.get('isbn13') or ''); r=RK.get(i); q=ND.get(i); raw=RAW.get(i)
            R=rknames(r) if r else set(); Q=ndlnames(q) if q else set(); M=set()
            for x in raw or []: M|={man(z) for z in re.split(r'[/／,、\[\]]|\s‖\s',x) if man(z)}|{man(re.sub(r'^\[?(原作|作画|漫画|著|作|画|原案|脚本|キャラクター原案|監修|構成|編)\]?','',z)) for z in re.split(r'[/／,、]',x)}
            if not (R or Q or M): continue
            ns+=1; seen|=R|Q|M
            if r: sk|={kn(x) for x in re.split('[/／,、]',r[6]) if kn(x)}
            if q:
                for x,k in q[5]: sk.add(kn(''.join(k.split(',')[:2])))
                for n,o in dcroles(q).items(): rl[n][o]+=1
            if R and Q:
                nb+=1
                for x in Q:
                    if x in R or any(x in y or y in x for y in R if len(x)>2 and len(y)>2): both[x]+=1; ex.setdefault(x,(i,r[5],' ; '.join(q[6])))
        if not ns: continue
        np+=1; hit=lambda s,k: any(x in seen or any((x in y or y in x) for y in seen if len(x)>2 and len(y)>2) for x in s) or (len(k)>2 and k in sk)
        for a in au+oa:
            s,k,ro=pe[a['name']]
            if not hit(s,k): extra.append((d['slug'],d['title'],a['name'],a.get('role') or '原作欄',ns,'・'.join(sorted(seen))[:160],'・'.join(x['name'] for x in au+oa)))
        for x,c in both.items():
            if c<max(1,nb*.8) or x in allp or any(x in y or y in x for y in allp if len(x)>2 and len(y)>2): continue
            kk={kn(''.join(k.split(',')[:2])) for i2 in [ex[x][0]] for n,k in ND[i2][5] if man(''.join(n.split(',')[:2]))==x}
            if kk&allk: continue
            miss.append((d['slug'],d['title'],x,rl[x].most_common(1)[0][0] if rl[x] else '',c,nb,ex[x][1],ex[x][2],'・'.join(a['name'] for a in au+oa+cr)))
        # 役割: 作者欄で「作画も」になっている人が、国会では原作だけ・別の人が作画
        for a in au:
            c=collections.Counter()
            for x in pe[a['name']][0]: c+=rl.get(x,collections.Counter())
            if not c: continue
            o=c.most_common(1)[0][0]; W=bool(re.search('原作|原案|原著|脚本|シナリオ|ストーリー|文$',o)); D=bool(re.search('漫画|まんが|マンガ|作画|劇画|画$|絵|コミカライズ|^著$|^作$|コミック|共著',o))
            if a.get('role') in('writer_artist','artist') and W and not D: role.append((d['slug'],d['title'],a['name'],a['role'],o,sum(c.values()),' ; '.join(f'{n}={x.most_common(1)[0][0]}' for n,x in rl.items() if x)[:200],'・'.join(x['name']+'('+str(x.get('role'))+')' for x in au)+' 原作欄:'+'・'.join(x['name'] for x in oa)))
    w('作者_資料にいない人',extra,['slug','題','人','役','資料の巻','資料の作者','頁の作者']); w('作者_足りない人',miss,['slug','題','足りない人','国会の役','両方に在る巻','比べた巻','楽天','国会','頁の作者']); w('作者_役ちがい',role,['slug','題','人','頁の役','国会の役','巻','国会の全員','頁の作者'])
    print('見た頁',np,'資料にいない',len({r[0] for r in extra}),'足りない',len({r[0] for r in miss}),collections.Counter(r[3] for r in miss).most_common(25),'役',len({r[0] for r in role}))
def kana():
    tk=[]; ak=[]; nt=na=0
    for f,d in P.items():
        K=kn(d['title_kana']); a=collections.Counter(); b=collections.Counter(); T=nz(d['title'])
        for ei,e,v in vols(d):
            i=str(v.get('isbn13') or ''); r=RK.get(i); q=ND.get(i)
            if q and nz(q[0])==T: a[kn(q[1])]+=1
            if r and nz(base(r[0]))==T: b[re.sub(r'(ダイ)?[0-9]+(カン)?$','',kn(r[1]))]+=1
        a.pop('',0); b.pop('',0)
        if a or b:
            nt+=1; x=a.most_common(1)[0][0] if a else ''; y=b.most_common(1)[0][0] if b else ''
            if K not in a and K not in b and not(b and any(z.startswith(K) and len(z)-len(K)<=8 for z in b)): tk.append((d['slug'],d['title'],d['title_kana'],x,y,'2つとも同じ' if x and x==y else '割れる' if x and y else '国会だけ' if x else '楽天だけ',sum(a.values()),sum(b.values())))
        for p in (d.get('authors') or [])+(d.get('original_authors') or []):
            if not p.get('kana'): continue
            n=man(p['name']); a=collections.Counter(); b=collections.Counter()
            for ei,e,v in vols(d):
                i=str(v.get('isbn13') or ''); r=RK.get(i); q=ND.get(i)
                if q:
                    for x,k in q[5]:
                        if man(''.join(z for z in x.split(',')[:2]))==n: a[kn(''.join(k.split(',')[:2]))]+=1
                if r:
                    X=re.split('[/／]',r[5]); Y=re.split('[/／]',r[6])
                    if len(X)==len(Y):
                        for x,k in zip(X,Y):
                            if man(x)==n: b[kn(k)]+=1
            a.pop('',0); b.pop('',0)
            if a or b:
                na+=1; k=kn(p['kana'])
                if k not in a and k not in b: x=a.most_common(1)[0][0] if a else ''; y=b.most_common(1)[0][0] if b else ''; ak.append((d['slug'],d['title'],p['name'],p['kana'],x,y,'2つとも同じ' if x and x==y else '割れる' if x and y else '国会だけ' if x else '楽天だけ'))
    w('よみ_題',tk,['slug','題','頁のよみ','国会','楽天','確かさ','国会の巻','楽天の巻']); w('よみ_作者',ak,['slug','題','人','頁のよみ','国会','楽天','確かさ']); print('題を見た',nt,collections.Counter(r[5] for r in tk),'作者を見た',na,collections.Counter(r[6] for r in ak),'人',len({r[2] for r in ak}))
if __name__=='__main__': globals()[sys.argv[1]]()
