from chk import *
from chk2 import ym,pub
def missing():
    """国会・楽天に在って、どの頁にも無い本のうち、在る頁と題も作者も同じ物"""
    have=set(); T=collections.defaultdict(list); A=alias(); 
    for f,d in P.items():
        L_=(d.get('authors') or [])+(d.get('original_authors') or [])+(d.get('credits') or []); pe=set()
        for a in L_: pe|={man(a['name'])}|A.get(man(a['name']),set())
        nums=collections.defaultdict(set)
        for ei,e,v in vols(d):
            if v.get('isbn13'): have.add(str(v['isbn13']))
            for x in v.get('variants') or []:
                if isinstance(x,dict) and x.get('isbn13'): have.add(str(x['isbn13']))
            nums[ei].add(v['number'])
        for t in {nz(d['title']),nz(d['title']+(d.get('subtitle') or ''))}: T[t].append((d,pe,nums))
    # 前に外した本
    drop=set()
    for p in ('../../data/seeds/isbn-loss-acknowledged.jsonl','../../data/seeds/harvested-not-on-page-ack.jsonl','../../data/seeds/edition-exclude.yml','../../data/seeds/non-manga-drop.yml','../../data/seeds/isbn-exclude.yml'):
        if os.path.exists(p): drop|=set(re.findall(r'97[89]\d{10}',open(p,encoding='utf-8').read()))
    o=[]; c=collections.Counter()
    for i in set(ND)|set(RK):
        if i in have: continue
        r=RK.get(i); q=ND.get(i); c['頁に無い本']+=1
        t={nz(base(r[0]))} if r else set()
        if q: t|={nz(q[0]),nz(re.split(' : ',q[0])[0])}
        nm=(rknames(r) if r else set())|(ndlnames(q) if q else set()); hit=None
        for x in t:
            for d,pe,nums in T.get(x,[]):
                if any(y in pe or any(y in z or z in y for z in pe if len(y)>2 and len(z)>2) for y in nm): hit=(d,nums)
        if not hit: continue
        c['題と作者が在る頁と同じ']+=1; d,nums=hit; n=None
        if q and q[2]:
            m=re.search(r'(\d+)',unicodedata.normalize('NFKC',q[2][0])); n=int(m[1]) if m else None
        if n is None and r:
            m=re.search(r'[\(\s第]\s*(\d{1,3})\s*(?:巻|集)?\s*\)?\s*$',unicodedata.normalize('NFKC',r[0])); n=int(m[1]) if m else None
        alln=set().union(*nums.values()) if nums else set(); tx=(r[0]+r[3]+r[2]+r[8] if r else '')+' '+(q[0]+' '.join(q[4])+q[9]+q[12] if q else '')
        k='特装・限定' if re.search('特装|限定|初回|付き|つき|同梱|DVD|CD|ドラマ|セット|BOX|小冊子|アニメイト|特別版|プレミアム',tx) else 'コンビニ版の疑い' if re.search('コンビニ|ムック|アンコール|remix|リミックス|My first|ワイド|スペシャル|廉価|傑作|ベスト|バンブー|プラチナ|カラー版|傑作選',tx,re.I) or (r and r[8]=='ムックその他') else '小説・ほか' if (r and not r[10].startswith('001001')) or (q and not any('Y84' in x or '726.1' in x for x in q[10]) and q[10]) else '頁に無い番号' if n and n not in alln else '番号なし' if n is None else '別の版(番号は在る)'
        if i in drop: k='前に外した・'+k
        c[k]+=1; o.append((d['slug'],d['title'],k,n,i,r[0] if r else '',(q[0]+' '+' '.join(q[2])) if q else '',(r[7] if r else '/'.join(q[7])),(r[9] if r else q[8]),(' '.join(q[4])+' '+q[9]) if q else r[3],len(alln),max([x for x in alln if isinstance(x,int)],default='')))
    w('巻_頁に無い',o,['slug','題','型','番号','ISBN','楽天','国会','社','日','叢書・版','頁の巻数','頁の最大']); print(c); print('頁に無い番号: 頁',len({x[0] for x in o if x[2]=='頁に無い番号'}))
def text():
    sy=collections.defaultdict(list); ca=collections.defaultdict(list); st=[]; ys=[]; bad=[]; de=collections.defaultdict(list); C=collections.Counter(); now=2026*12+11; en=[]
    for f,d in P.items():
        s=(d.get('synopsis') or '').strip(); C[d.get('status')]+=1
        if len(s)>30: sy[nz(s)[:120]].append(d)
        if d.get('catch'): ca[nz(d['catch'])].append(d)
        if s and (len(re.findall('[ぁ-んァ-ヶ一-鿿]',s))<len(s)*.3 or re.search(r'\(Source|<br|&[a-z]+;|</?i>|出典[:：]|MangaUpdates|~!|!~',s)): bad.append((d['slug'],d['title'],s[:120]))
        D=[ym(v.get('release_date')) for _,e,v in vols(d)]; D=[x for x in D if x]
        for _,e,v in vols(d):
            t=(v.get('description') or '').strip()
            if len(t)>40: de[nz(t)[:100]].append((d['slug'],v['number']))
        if D:
            if d.get('status')=='ongoing' and now-max(D)>=60: st.append((d['slug'],d['title'],len(D),max(D)//12,'連載中なのに最後の巻が5年以上前'))
            if d.get('status')=='ongoing' and 36<=now-max(D)<60: st.append((d['slug'],d['title'],len(D),max(D)//12,'連載中なのに最後の巻が3〜5年前'))
            y=d.get('year_started')
            if y and min(D)//12-y>=5: ys.append((d['slug'],d['title'],y,min(D)//12,len(D),d.get('anilist_id') or '',d.get('demographic')))
            ye=d.get('year_ended')
            if d.get('status')=='completed' and max(D)>now: st.append((d['slug'],d['title'],len(D),max(D)//12,'完結なのにこれから出る巻が在る'))
        a=(d.get('alternative_titles') or {}).get('en')
        if a and re.search('[ぁ-んァ-ヶ一-鿿]',a): en.append((d['slug'],d['title'],a))
    S=[(len(v),*(x['slug']+'='+x['title'] for x in v[:4])) for v in sy.values() if len(v)>1 and len({nz(x['title'])[:4] for x in v})>1]; K=[(len(v),v[0]['catch'],*(x['slug']+'='+x['title'] for x in v[:3])) for v in ca.values() if len(v)>1]; E=[(len(v),*(f'{a}:{b}' for a,b in v[:4])) for v in de.values() if len(v)>1]
    w('あらすじ_同じ文',S,['頁']); w('キャッチ_同じ文',K,['頁']); w('巻説明_同じ文',E,['巻']); w('あらすじ_外国語や記号',bad,['slug','題','文']); w('状態_古い',st,['slug','題','巻','最後の年','型']); w('始まりの年_早すぎ',ys,['slug','題','年','最古の巻','巻','AniList','対象']); w('英語の題_日本語',en,['slug','題','英題'])
    print(C,collections.Counter(r[4] for r in st))
if __name__=='__main__': globals()[sys.argv[1]]()
