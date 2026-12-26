from chk import *
from chk2 import ym,pub
HE={'シャ':'sha','シュ':'shu','ショ':'sho','チャ':'cha','チュ':'chu','チョ':'cho','ジャ':'ja','ジュ':'ju','ジョ':'jo','キャ':'kya','キュ':'kyu','キョ':'kyo','ニャ':'nya','ニュ':'nyu','ニョ':'nyo','ヒャ':'hya','ヒュ':'hyu','ヒョ':'hyo','ミャ':'mya','ミュ':'myu','ミョ':'myo','リャ':'rya','リュ':'ryu','リョ':'ryo','ギャ':'gya','ギュ':'gyu','ギョ':'gyo','ビャ':'bya','ビュ':'byu','ビョ':'byo','ピャ':'pya','ピュ':'pyu','ピョ':'pyo'}
B1=dict(zip('アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲンガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポァィゥェォ','a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho ma mi mu me mo ya yu yo ra ri ru re ro wa o n ga gi gu ge go za ji zu ze zo da ji zu de do ba bi bu be bo pa pi pu pe po a i u e o'.split()))
def rom(k):
    k=re.sub('(マンガカ|イラスト)$','',re.sub(r'[\s・･ー]','',unicodedata.normalize('NFKC',k or ''))); o='';i=0
    while i<len(k):
        if k[i:i+2] in HE: o+=HE[k[i:i+2]]; i+=2; continue
        if k[i]=='ッ': o+='*'; i+=1; continue
        o+=B1.get(k[i],k[i].lower()); i+=1
    o=re.sub(r'\*(.)',r'\1\1',o); return sq(o)
def sq(s): s=re.sub('[^a-z]','',unicodedata.normalize('NFKD',s).lower()); s=re.sub(r'ou|oo|oh(?=[^aiueo]|$)','o',s); s=re.sub('uu','u',s); s=s.replace('tch','cch').replace('mb','nb').replace('mp','np').replace('mm','nm'); return re.sub(r'(.)\1',r'\1',s)
def key(s): return ''.join(sorted(s))
def names():
    a=[];b=[];c=[];e=[];u=[]; C=collections.Counter()
    for f,d in P.items():
        k=d['title_kana']; C['頁']+=1
        if re.search(r'[|]',k): a.append((d['slug'],d['title'],k,'区切りの記号'))
        elif re.search('[一-鿿]',k): a.append((d['slug'],d['title'],k,'漢字'))
        elif re.search('[ぁ-ゖ]',k): a.append((d['slug'],d['title'],k,'ひらがな'))
        elif re.search(r'[a-zA-Z]',k) and re.search(r'[ァ-ヺ]',k) : a.append((d['slug'],d['title'],k,'英字が残る'))
        elif re.search(r'\d',k): a.append((d['slug'],d['title'],k,'数字が残る'))
        elif not re.search(r'[ァ-ヺ]',k): a.append((d['slug'],d['title'],k,'かなが無い'))
        elif re.search(r'[=:;!?\[\]()（）「」.,。、!-/]',k): a.append((d['slug'],d['title'],k,'記号'))
        L_=(d.get('authors') or [])+(d.get('original_authors') or []); ks=collections.defaultdict(set)
        for p in L_:
            n=p['name']; q=p.get('kana') or ''
            if re.search('(マンガカ|イラスト|イラストレーター|サッカ|ショウセツカ|キャクホンカ)$',q) and not re.search('(イラスト|作家|漫画家)',n): b.append((d['slug'],d['title'],n,q))
            if re.fullmatch(r'[A-Z][A-Za-z\'-]+[a-z][A-Z][a-z]+',n) or re.fullmatch(r'[A-Z][a-z]+, ?[A-Z].*',n): c.append((d['slug'],d['title'],n))
            if n=='(unknown)' or not n.strip(): u.append((d['slug'],d['title'],d.get('publisher'),sum(1 for _ in vols(d))))
            if q: ks[kn(q)].add(n)
            ks['='+man(n)].add(n+'#'+str(L_.index(p)) )
        for x,s in ks.items():
            if len(s)>1 and x not in('','='): e.append((d['slug'],d['title'],x,'・'.join(sorted(s))))
    w('よみ_字がまざる',a,['slug','題','よみ','型']); w('作者よみ_職業つき',b,['slug','題','人','よみ']); w('作者_英字つながり',c,['slug','題','人']); w('作者_二重',e,['slug','題','よみ','人']); w('作者_不明',u,['slug','題','社','巻'])
    print(collections.Counter(r[3] for r in a),'職業つきの人',len({r[2] for r in b}),'頁',len({r[0] for r in b}),'英字',len({r[0] for r in c}),len({r[2] for r in c}),'二重',len({r[0] for r in e}))
def titlechr():
    o=[]; n=0
    for f,d in P.items():
        T={nz(d['title']),nz(d['title']+(d.get('subtitle') or ''))}; a=collections.Counter(); m=0; ex=None
        for ei,e,v in vols(d):
            i=str(v.get('isbn13') or ''); r=RK.get(i); q=ND.get(i)
            if not(r and q): continue
            x={nz(base(r[0])),nz(base(r[0])+r[2]),nz(r[0])}; y={nz(q[0]),nz(re.split(' : ',q[0])[0]),nz(q[0]+''.join(q[3]))}; z=x&y
            if not z: continue
            m+=1
            if not(T&(x|y)): a[nz(re.split(' : ',q[0])[0])]+=1; ex=ex or (i,r[0],q[0])
        if m: n+=1
        if m and sum(a.values())>=max(1,m*.7): o.append((d['slug'],d['title'],d.get('subtitle') or '',ex[1],ex[2],m,ex[0],nz(d['title'])in nz(ex[2]) or nz(ex[2]) in nz(d['title'])))
    w('題_字がちがう',o,['slug','題','副題','楽天','国会','巻','ISBN','片方が片方を含む']); print('見た頁',n,collections.Counter(r[7] for r in o))
def volauthor():
    A=alias(); o=[]
    for f,d in P.items():
        L_=(d.get('authors') or [])+(d.get('original_authors') or [])+(d.get('credits') or []); pe=set(); pk=set()
        for a in L_: pe|={man(a['name'])}|A.get(man(a['name']),set()); pk.add(kn(re.sub('マンガカ$','',a.get('kana') or '')))
        pk.discard(''); ok=[];ng=[]
        for ei,e,v in vols(d):
            i=str(v.get('isbn13') or ''); r=RK.get(i); q=ND.get(i)
            if not(r and q): continue
            nm=rknames(r)|ndlnames(q); k={kn(x) for x in re.split('[/／,、]',r[6])}|{kn(''.join(y.split(',')[:2])) for x,y in q[5]}
            h=any(x in pe or any(x in y or y in x for y in pe if len(x)>1 and len(y)>1) for x in nm) or bool((k-{''})&pk)
            (ok if h else ng).append((e['label'],v['number'],i,r[0],r[5],r[7]))
        if ok and ng: o.append((d['slug'],d['title'],'・'.join(a['name'] for a in L_),len(ok),len(ng),*ng[0]))
    w('巻_作者が違う',o,['slug','題','作者','合う巻','違う巻','版','巻','ISBN','楽天の題','楽天の作者','社'])
def aniauth():
    import gzip; al={}
    for p in ('../anilist-manga-dump-v3.jsonl.gz','../anilist-delta.jsonl'):
        for l in (gzip.open(p,'rt',encoding='utf-8') if p.endswith('gz') else open(p,encoding='utf-8')):
            try: x=json.loads(l)
            except Exception: continue
            st=(x.get('staff') or {}); ed=(st.get('edges') or st.get('nodes') or []) if isinstance(st,dict) else st
            nm=[((y.get('node') or y).get('name') or {}) for y in ed if not re.search('Assistant|Translat|Letter|Edit|Touch',y.get('role') or '')]
            nm=[(g.get('native') or '',g.get('full') or '',g.get('alternative') or []) for g in nm]
            if x['id'] in al and not nm: nm=al[x['id']][3]
            t=x.get('title') or {}; al[x['id']]=(t.get('native') or '',t.get('romaji') or '',t.get('english') or '',nm,x.get('volumes'),(x.get('startDate') or {}).get('year'),x.get('status'),x.get('format'),x.get('synonyms') or [])
    pickle.dump(al,open('al.pkl','wb')); A=alias(); o=[]; C=collections.Counter(); st=[]
    adj={}
    for l in open('../anilist-gate-adjudication.tsv',encoding='utf-8'):
        z=l.rstrip('\n').split('\t'); adj[z[1]]=z[4]
    for f,d in P.items():
        a=d.get('anilist_id')
        if a not in al: continue
        x=al[a]; C['結んだ']+=1; L_=(d.get('authors') or [])+(d.get('original_authors') or [])+(d.get('credits') or []); pe=set(); pr=set()
        for q in L_: pe|={man(q['name'])}|A.get(man(q['name']),set()); pr.add(key(rom(q.get('kana'))));
        for q in L_:
            if re.search('[A-Za-z]',q['name']): pr.add(key(sq(q['name'])))
        pr.discard(''); S=[y for y in x[3] if y[0] or y[1]]
        # 資料(国会・楽天)の作者も足す
        for ei,e,v in list(vols(d))[:3]:
            i=str(v.get('isbn13') or '')
            if i in RK: pe|=rknames(RK[i])
            if i in ND: pe|=ndlnames(ND[i])
        def hit(y): return man(y[0]) in pe or any(man(z) in pe for z in y[2] if z) or any(man(y[0]) and len(z)>1 and (man(y[0]) in z or z in man(y[0])) for z in pe) or key(sq(y[1])) in pr or any(key(sq(z)) in pr for z in y[2] if z)
        ok=not S or any(hit(y) for y in S); N={nz(d['title']),nz(d['title']+(d.get('subtitle') or ''))}
        nk=sq(x[1]); mk=sq(rom(d['title_kana'])); T=any(like(nz(y),z) for y in [x[0],*x[8]] if y for z in N) or (nk and mk and (like(nk,mk) and len(os.path.commonprefix([nk,mk]))>=5)); yr=x[5]; y0=d.get('year_started')
        if not S: C['作者の資料なし']+=1
        if not ok or not T: o.append((d['slug'],d['title'],'・'.join(q['name'] for q in L_),y0,a,x[0],'・'.join(y[0] or y[1] for y in S)[:80],yr,('題' if not T else '')+('作者' if not ok else ''),abs(yr-y0) if yr and y0 else '',adj.get(str(a),''),x[7],(d.get('alternative_titles') or {}).get('en') or '',bool(d.get('synopsis'))))
        if d.get('status')=='ongoing' and x[6]=='FINISHED': st.append((d['slug'],d['title'],sum(1 for _ in vols(d)),x[4],max((str(v.get('release_date') or '') for _,e,v in vols(d)),default=''),ok and T))
    w('AniList_別の作品2',o,['slug','題','作者','年','anilist','AniListの題','AniListの作者','年','違い','年の差','前の裁定','形','英語の題','あらすじ']); w('状態_AniListは完結',st,['slug','題','巻','AniList巻','最後の巻','結び先が合う']); print(C,collections.Counter(r[8] for r in o),collections.Counter(r[10] for r in o),'状態',len(st))
if __name__=='__main__': globals()[sys.argv[1]]()
