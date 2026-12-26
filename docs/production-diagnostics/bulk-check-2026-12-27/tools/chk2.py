from chk import *
def ym(s):
    s=unicodedata.normalize('NFKC',str(s or '')); m=re.search(r'(\d{4})\D+(\d{1,2})',s) or re.search(r'(\d{4})(\d{2})',s)
    return int(m[1])*12+int(m[2])-1 if m and 1<=int(m[2])<=12 else None
KA=['角川書店','エンターブレイン','メディアファクトリー','アスキーメディアワークス','富士見書房','角川','中経出版','メディアワークス','アスキー','主婦の友社角川','ビーズログ','角川マガジンズ','角川グループパブリッシング','富士見ファンタジア','kadokawa']
def pub(s):
    s=nz(re.sub(r'(株式会社|有限会社|発売|発行|\(.*?\)|（.*?）|\[.*?\])','',str(s or '')))
    if any(nz(k) in s for k in KA): return 'kadokawa'
    for a,b in (('集英社','集英社'),('小学館','小学館'),('講談社','講談社'),('秋田書店','秋田書店'),('白泉社','白泉社'),('双葉社','双葉社'),('芳文社','芳文社'),('祥伝社','祥伝社'),('朝日ソノラマ','朝日'),('朝日新聞','朝日'),('スクウェアエニックス','スクエニ'),('スクエアエニックス','スクエニ'),('エニックス','スクエニ'),('ぶんか社','ぶんか社'),('海王社','ぶんか社'),('宙','宙'),('おおぞら','宙'),('リブレ','リブレ'),('ビブロス','リブレ'),('竹書房','竹書房'),('徳間','徳間'),('幻冬舎','幻冬舎'),('コアマガジン','コアマガジン'),('一迅社','一迅社'),('スタジオdna','一迅社'),('ソフトバンク','sb'),('sbクリエイティブ','sb'),('マイクロマガジン','マイクロ'),('マッグガーデン','マッグ'),('ホーム社','集英社'),('潮出版','潮'),('学研','学研'),('学習研究社','学研'),('日本文芸社','日文'),('主婦と生活','主婦と生活'),('ワニマガジン','ワニ'),('新書館','新書館'),('少年画報','少年画報'),('リイド','リイド'),('大都社','大都社'),('ハーパーコリンズ','ハーパー'),('ハーレクイン','ハーパー')):
        if nz(a) in s: return b
    return s
def num():
    n1=[];n2=[];n3=[];n4=[]; c=collections.Counter()
    for f,d in P.items():
        for ei,e,v in vols(d):
            i=str(v.get('isbn13') or ''); r=RK.get(i); q=ND.get(i)
            if not i or not(r or q): continue
            row=(d['slug'],d['title'],e['label'],v['number'],i)
            # 巻の番号
            def nn(s):
                s=unicodedata.normalize('NFKC',s or ''); m=re.search(r'(\d+)\D*$',s); return int(m[1]) if m else None
            a=None
            if q and q[2]:
                m=re.fullmatch(r'\D*(\d+)\D*',unicodedata.normalize('NFKC',q[2][0])); a=int(m[1]) if m else None
            b=None
            if r:
                t=unicodedata.normalize('NFKC',r[0]); m=re.search(r'[\(\s第]\s*(\d{1,3})\s*(?:巻|集)?\s*\)?\s*$',t); b=int(m[1]) if m else None
            if a is not None or b is not None:
                c['番号を見た']+=1
                if a is not None and b is not None and a==b and a!=v['number']: n1.append((*row,a,b,'2つとも同じ',r[0],q[0]+' '+q[2][0]))
                elif (a is None or b is None) and (a if a is not None else b)!=v['number']: n1.append((*row,a,b,'片方だけ',r[0] if r else '',q[0]+' '+' '.join(q[2]) if q else ''))
            # 発売日
            x=ym(v.get('release_date')); y=ym(r[9]) if r else None; z=ym(q[8]) if q else None
            if x and (y or z):
                c['日付を見た']+=1
                if y and z and abs(y-z)<=2 and min(abs(x-y),abs(x-z))>=4: n2.append((*row,v['release_date'],r[9],q[8],'2つとも同じ'))
                elif not(y and z) and abs(x-(y or z))>=4: n2.append((*row,v['release_date'],r[9] if r else '',q[8] if q else '','片方だけ'))
            # 出版社
            x=pub(v.get('publisher') or e.get('publisher')); y=pub(r[7]) if r else ''; Z={pub(p) for p in q[7]} if q else set()
            if x and (y or Z):
                c['出版社を見た']+=1
                if x!=y and x not in Z and not any(x in o or o in x for o in Z|{y} if o):
                    n3.append((*row,v.get('publisher') or e.get('publisher'),r[7] if r else '','/'.join(q[7]) if q else '','2つとも同じ' if y and Z and (y in Z or any(y in o or o in y for o in Z)) else '割れる' if y and Z else '片方だけ'))
        # 版の種類(版ごと)
        for e in d.get('editions') or []:
            V=[(v,RK.get(str(v.get('isbn13'))),ND.get(str(v.get('isbn13')))) for v in e.get('volumes') or []]
            sz=collections.Counter(r[8] for v,r,q in V if r); cm=collections.Counter()
            for v,r,q in V:
                if q:
                    m=re.search(r'(\d{2})(?:×\d+)?\s*cm',q[12]); 
                    if m: cm[int(m[1])]+=1
            ed=collections.Counter(q[9] for v,r,q in V if q and q[9]); c['版を見た']+=bool(sz or cm)
            B=e['type']=='bunkobon'; s=sz.most_common(1)[0][0] if sz else ''; h=cm.most_common(1)[0][0] if cm else 0
            why=''
            if not B and s=='文庫' and h in (15,16,0): why='文庫なのに'+e['label']
            elif not B and h in (15,16) and s in('','文庫'): why='文庫の大きさなのに'+e['label']
            elif B and s=='コミック' and h>=17: why='文庫でないのに文庫版'
            elif e['type']=='standard' and ed and re.search('新装|完全|愛蔵|豪華|復刻|新版|改訂|決定',ed.most_common(1)[0][0]) and ed.most_common(1)[0][1]>=max(1,len(V)*.6): why='国会は「'+ed.most_common(1)[0][0]+'」'
            if why: n4.append((d['slug'],d['title'],e['label'],e.get('imprint'),len(V),why,s,h,V[0][0].get('isbn13'),len(d['editions'])))
    H=['slug','題','版','巻','ISBN']; w('巻_番号',n1,H+['国会','楽天','確かさ','楽天の題','国会の題']); w('巻_発売日',n2,H+['頁','楽天','国会','確かさ']); w('巻_出版社',n3,H+['頁','楽天','国会','確かさ']); w('版_種類',n4,['slug','題','版','レーベル','巻','訳','楽天の大きさ','国会のcm','ISBN','頁の版の数'])
    print(c); 
    for n,k in ((n1,7),(n2,8),(n3,8)): print(collections.Counter(r[k] for r in n),'頁',len({r[0] for r in n}))
    print(collections.Counter(re.sub('「.*','',r[5]) for r in n4))
def misc():
    I=collections.defaultdict(set); cov=[]; sc=[]; sp=[]; T=collections.defaultdict(list); c=collections.Counter(); A=alias()
    for f,d in P.items():
        T[nz(d['title'])].append(d)
        cl=collections.Counter(); gn=collections.Counter(); sz=collections.Counter(); n=0; cu=collections.Counter()
        for ei,e,v in vols(d):
            i=str(v.get('isbn13') or ''); u=v.get('cover_url') or ''; n+=1
            if i: I[i].add(d['slug'])
            if u: cu[u.split('?')[0]]+=1
            m=re.search(r'(97[89]\d{10})',u)
            if i and m and m[1]!=i:
                r=RK.get(i); r2=RK.get(m[1]); same=bool(r and r2 and nz(base(r[0]))==nz(base(r2[0])))
                cov.append((d['slug'],d['title'],e['label'],v['number'],i,m[1],'同じ題' if same else '別の題' if r and r2 else '不明',r[0] if r else '',r2[0] if r2 else ''))
            r=RK.get(i); q=ND.get(i)
            if q: cl['漫' if any('Y84' in x or '726.1' in x or 'KC486' in x or 'Y16' in x for x in q[10]) else '他' if q[10] else '空']+=1
            if r: gn['漫' if r[10].startswith('001001') else r[10][:6]]+=1; sz[r[8]]+=1
        if (cl or gn) and not cl.get('漫') and not gn.get('漫'):
            i=next(str(v['isbn13']) for _,e,v in vols(d) if v.get('isbn13')); q=next((ND[str(v['isbn13'])] for _,e,v in vols(d) if str(v.get('isbn13')) in ND),None)
            sc.append((d['slug'],d['title'],'・'.join(a['name'] for a in d['authors']),n,dict(cl),dict(gn),dict(sz),' '.join(q[10]) if q else '',i,bool(d.get('anilist_id'))))
        c['書影2巻が同じ']+=any(x>1 for x in cu.values())
    dup=collections.Counter(); D=[]
    for i,s in I.items():
        if len(s)>1: dup[tuple(sorted(s))]+=1
    for s,k in dup.items(): D.append((k,*s))
    for t,x in T.items():
        if len(x)<2: continue
        for a in range(len(x)):
            for b in range(a+1,len(x)):
                X={man(q['name']) for q in (x[a].get('authors') or [])+(x[a].get('original_authors') or [])}; Y={man(q['name']) for q in (x[b].get('authors') or [])+(x[b].get('original_authors') or [])}
                for q in list(X): X|=A.get(q,set())
                if X&Y: sp.append((x[a]['slug'],x[b]['slug'],x[a]['title'],'・'.join(q['name'] for q in x[a]['authors']),'・'.join(q['name'] for q in x[b]['authors']),x[a].get('year_started'),x[b].get('year_started'),sum(1 for _ in vols(x[a])),sum(1 for _ in vols(x[b])),(x[a].get('subtitle') or '')+' / '+(x[b].get('subtitle') or ''),x[a]['editions'][0].get('publisher') if x[a]['editions'] else '',x[b]['editions'][0].get('publisher') if x[b]['editions'] else ''))
    w('書影_別のISBN',cov,['slug','題','版','巻','ISBN','絵のISBN','同じ題か','題1','題2']); w('漫画でない疑い',sc,['slug','題','作者','巻','国会','楽天','大きさ','国会の分類','ISBN','AniList']); w('頁_同じISBN',D,['冊','slug1','slug2']); w('頁_同じ題と作者',sp,['slug1','slug2','題','作者1','作者2','年1','年2','巻1','巻2','副題','社1','社2'])
    print(c,collections.Counter(r[6] for r in cov),'AniListに在る',sum(r[9] for r in sc))
def anilist():
    import gzip; al={}
    for p in ('../anilist-manga-dump-v3.jsonl.gz','../anilist-delta.jsonl'):
        if not os.path.exists(p): continue
        for l in (gzip.open(p,'rt',encoding='utf-8') if p.endswith('gz') else open(p,encoding='utf-8')):
            try: o=json.loads(l)
            except Exception: continue
            t=o.get('title') or {}; st=(o.get('staff') or {}); ed=st.get('edges') or st.get('nodes') or [] if isinstance(st,dict) else st
            nm=[]
            for x in ed:
                n=x.get('node') or x; g=n.get('name') or {}; nm.append((g.get('native') or '',g.get('full') or '',x.get('role') or ''))
            if o['id'] in al and not nm: nm=al[o['id']][4]
            al[o['id']]=(t.get('native') or '',t.get('romaji') or '',t.get('english') or '',o.get('synonyms') or [],nm,o.get('volumes'),(o.get('startDate') or {}).get('year'),o.get('status'),o.get('format'),o.get('isAdult'),o.get('countryOfOrigin'))
    print('AniList',len(al),list(al.items())[0]); A=alias(); bad=[]; mult=collections.defaultdict(list); n=0; en=[]
    for f,d in P.items():
        a=d.get('anilist_id')
        if not a or a not in al: continue
        n+=1; x=al[a]; mult[a].append(d['slug']); N={nz(d['title']),nz(d['title']+(d.get('subtitle') or ''))}
        tt=any(like(nz(y),z) for y in [x[0],*x[3]] if y for z in N); pe=set()
        for q in (d.get('authors') or [])+(d.get('original_authors') or []): pe|={man(q['name'])}|A.get(man(q['name']),set())
        S={man(y[0]) for y in x[4] if y[0]}; ro={re.sub('[^a-z]','',y[1].lower()) for y in x[4]}; aa=not S or any(s in pe or any(s in z or z in s for z in pe if len(z)>1) for s in S)
        yr=x[6]; y0=d.get('year_started'); far=bool(yr and y0 and abs(yr-y0)>=6)
        if (not tt) or (not aa): bad.append((d['slug'],d['title'],'・'.join(q['name'] for q in d['authors']),y0,a,x[0],'・'.join(y[0] for y in x[4])[:80],yr,'題も作者も違う' if not tt and not aa else '題が違う' if not tt else '作者が違う',far,x[8],x[10]))
    w('AniList_別の作品',bad,['slug','題','作者','年','anilist','AniListの題','AniListの作者','年','違い','年が離れる','形','国']); m=[(k,len(v),*v) for k,v in mult.items() if len(v)>1]; w('AniList_重なり',m,['anilist','頁','slug']); print('結んだ頁',n,collections.Counter(r[8] for r in bad),'重なり',len(m),sum(r[1] for r in m))
if __name__=='__main__': globals()[sys.argv[1]]()
