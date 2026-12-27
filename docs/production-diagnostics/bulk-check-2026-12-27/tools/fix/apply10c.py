# 続き: 片方によみが無くて作者の頁に並んでいなかった同じ人(10組)+ 週次で新しい人を足す時に「書かれ方だけ違う人」を知らせる
import io,json,os,re,shutil,sys,pickle,collections,yaml
os.chdir('.'); sys.path.insert(0,'scripts'); sys.path.insert(0,'.cache/fix1227'); import _kana_rules as KR; from kyuji import P as PAIRS
GO='--go' in sys.argv; G='ユーザ Go「まず2と3終わらせて。」(2026-12-27)'; B='.cache/fix1227/bak/10c__'
N=pickle.load(open('.cache/fix1227/now.pkl','rb')); O=json.load(io.open('.cache/fix1227/akeys-old.json',encoding='utf-8')); pg=collections.defaultdict(set)
for f,d in N.items():
    for x in('authors','original_authors'):
        for a in d.get(x) or []: pg[a['name']].add(f[:-4])
C=[('PEACH-PIT','pichipitto',['Peach-Pit','PEACH‐PIT'],'国会図書館の作者見出しが同じ・横線の字の種類と大文字小文字だけ'),('ガールズ&パンツァー製作委員会',None,['ガールズ＆パンツァー製作委員会'],'「&」の全角半角だけ'),('ガールズ&パンツァー劇場版製作委員会',None,['ガールズ＆パンツァー劇場版製作委員会'],'「&」の全角半角だけ'),
('MAGES. Chiyo St.Inc.',None,['MAGES. Chiyo st.inc'],'大文字小文字だけ'),('高木信孝','takaginobuyuki',['髙木信孝'],'国会図書館の作者見出しが同じ'),('唐沢なをき','karasawanaoki',['唐澤なをき'],'国会図書館の作者見出しが同じ'),('高橋三千綱','takahashimichitsuna',['髙橋三千綱'],'小説家・字体だけの違い'),
('殿ヶ谷美由記','tonogayamiyuki',['殿ケ谷美由記'],'ヶの大小だけ(国会図書館の見出しは 殿ヶ谷, 美由記)'),('ジジ＆ピンチ','jijipinchi',['ジジ&ピンチ'],'「＆」の全角半角だけ'),('城戸口静','kidoguchishizuka',['城戸口靜'],'字体だけの違い'),('藪野続久','yabunotsuzuku',['薮野続久'],'字体だけの違い(楽天も 藪野続久)')]
TV='data/seeds/author-name-variants.tsv'; s=io.open(TV,encoding='utf-8',newline='').read(); K=json.load(io.open('data/seeds/author-keys.json',encoding='utf-8')); T=set(); log=[]
for c,ad,vs,why in C:
    assert c not in KR.name_variants()
    for v in vs: assert v in pg and v not in KR.name_variants(),v; s+=f'{v}\t{c}\t{why}\n'
    if ad and c not in K:
        o=[v for v in vs if K.get(v)==ad]; assert len(o)==1 and o[0] not in O,(c,o); K[c]=ad; K.pop(o[0])
    if ad: assert K[c]==ad,(c,K.get(c))
    for v in vs: assert v not in O,(v,'公開済み'); K.pop(v,None)
    for n in[c]+vs: T|=pg[n]
    y=KR.yomi_table().get(re.sub(r'\s','',c)) or KR._kana_only(c); print(c,K.get(c),'よみ',y,{n:len(pg[n]) for n in[c]+vs},{a.get('kana') for n in [c]+vs for f in pg[n] for x in('authors','original_authors') for a in N[f+'.yml'].get(x) or [] if a['name']==n})
    log.append(dict(op='author-name-merge',name=c,address=K.get(c),variants=vs,pages=sorted(set().union(*(pg[v] for v in vs))),evidence=why,go=G,at='2026-12-27',backup='.cache/fix1227/bak (10c__)',reversible=True))
v=list(K.values()); assert len(v)==len(set(v)) and not {x[0] for x in O.values()}-set(v)
print('頁',len(T))
p='scripts/_kana_rules.py'; k=io.open(p,encoding='utf-8',newline='').read(); nl='\r\n' if '\r\n' in k[:3000] else '\n'; a='_SPELL: dict | None = None'+nl; assert k.count(a)==1 and 'def name_key' not in k
ps=[x for x in PAIRS.split() if len(x)==2 and x[0]!=x[1]]; ln=[' '.join(ps[i:i+36]) for i in range(0,len(ps),36)]
k=k.replace(a,('''# 旧字体・異体字 → 今の字(同じ字の書き方の違いだけ)。 name_key が使う
_OLD_FORMS = """
'''+'\n'.join(ln)+'''
"""
_OLD = str.maketrans({x[0]: x[1] for x in _OLD_FORMS.split()})


def name_key(name: str | None) -> str:
    """書かれ方の違い(記号・空白・大文字小文字・旧字体・「株式会社」)を除いた名前。 これが同じ2つの名前は、同じ人かもしれない。
    ★「かもしれない」だけ(kai と KAI は別の人のことが多い)= 自動ではまとめない。 国会図書館の作者見出しで確かめてから author-name-variants.tsv に書く。"""
    s = unicodedata.normalize("NFKC", re.sub("[\\ufe00-\\ufe0f\\U000e0100-\\U000e01ef]", "", str(name or ""))).translate(_OLD)
    return re.sub(r"[\\W_]+", "", re.sub("株式会社|有限会社", "", s)).lower()


''').replace('\n',nl)+a)
t='    assert other_spellings("髙田郁")'; assert k.count(t)==1
k=k.replace(t,'    assert name_key("さいとう・プロ") == name_key("さいとうプロ") and name_key("竹宮惠子") == name_key("竹宮恵子") and name_key("楢󠄀崎ねねこ") == name_key("楢崎ねねこ") and name_key("明") != name_key("明石")'+nl+t)
p2='scripts/_author_keys.py'; q=io.open(p2,encoding='utf-8',newline='').read(); n2='\r\n' if '\r\n' in q[:3000] else '\n'
def rp(a,b):
    global q
    a=a.replace('\n',n2); b=b.replace('\n',n2); assert q.count(a)==1,a; q=q.replace(a,b)
rp('''    out = []
    for m in re.finditer(r"^(?:original_)?authors''','''    out, nokana = [], []
    for m in re.finditer(r"^(?:original_)?authors''')
rp('''                out.append((str(a["name"]).strip(), str(a.get("romaji") or "")))
    return fn[:-4], out''','''                out.append((str(a["name"]).strip(), str(a.get("romaji") or "")))
            elif isinstance(a, dict) and a.get("name"):
                nokana.append(str(a["name"]).strip())
    return fn[:-4], out, nokana


def twins(new: set, known: set) -> list:
    """新しい名前のうち、台帳の誰かと「書かれ方だけ」が違う物(同じ人なら作者の頁が2つに割れる・片方の作品が並ばない)。"""
    from _kana_rules import name_key
    at = collections.defaultdict(list)
    for n in known:
        at[name_key(n)].append(n)
    return sorted((n, sorted(x for x in at[name_key(n)] if x != n)) for n in new if name_key(n) and any(x != n for x in at[name_key(n)]))''')
rp('''    for _, au in pages:                       # 頁の名前順''','''    for _, au, _ in pages:                    # 頁の名前順''')
rp('''bad = sorted({st for st, au in pages for nm''','''bad = sorted({st for st, au, _ in pages for nm'''); rp('''norom = sorted({nm for _, au in pages for nm''','''norom = sorted({nm for _, au, _ in pages for nm''')
rp('''    if a.add and new:
''','''    # ★新しい人・よみの無い人が、前から居る人と書かれ方だけ違わないか(2026-12-27: 「さいとうプロ」と「さいとう・プロ」型 46組)
    tw = twins(set(new) | {n for _, _, nk in pages for n in nk if n not in reg}, set(reg) | set(new))
    if tw:
        print(f"  ★書かれ方だけ違う人 {len(tw)}(同じ人なら data/seeds/author-name-variants.tsv に1行。 別の人ならそのまま):")
        for n, xs in tw[:20]:
            print(f"     {n} ↔ {'、'.join(xs)}")
    if a.add and new:
''')
if GO:
    for f in(TV,'data/seeds/author-keys.json',p,p2):
        b=B+f.replace('/','__'); assert not os.path.exists(b); shutil.copy2(f,b)
    os.makedirs('.cache/fix1227/v2bak7',exist_ok=True)
    for x in T:
        if not os.path.exists(f'.cache/fix1227/v2bak7/{x}.yml'): shutil.copy2(f'data/manga.v2/{x}.yml','.cache/fix1227/v2bak7/')
    io.open(TV,'w',encoding='utf-8',newline='').write(s); io.open('data/seeds/author-keys.json','w',encoding='utf-8',newline='\n').write(json.dumps(dict(sorted(K.items())),ensure_ascii=False,indent=0)+'\n')
    io.open(p,'w',encoding='utf-8',newline='').write(k); io.open(p2,'w',encoding='utf-8',newline='').write(q)
    Y='data/seeds/author-yomi.yml'; shutil.copy2(Y,B+Y.replace('/','__')); y=io.open(Y,encoding='utf-8',newline='').read(); nl='\r\n' if '\r\n' in y[:3000] else '\n'; assert 'PEACH-PIT' not in y
    y=y.rstrip('\r\n')+nl+'  "PEACH-PIT": ピーチピット'+nl; yaml.load(y,Loader=yaml.CSafeLoader); io.open(Y,'w',encoding='utf-8',newline='').write(y)
    io.open('data/seeds/author-yomi-changelog.jsonl','a',encoding='utf-8',newline='\n').write(json.dumps(dict(op='author-yomi',name='PEACH-PIT',before=None,after='ピーチピット',evidence='同じ作者にまとめた名前のよみ',go=G,at='2026-12-27',backup=B+Y.replace('/','__'),reversible=True),ensure_ascii=False)+'\n')
    io.open('data/seeds/author-overrides-changelog.jsonl','a',encoding='utf-8',newline='\n').write(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in log)); io.open('.cache/fix1227/only10c.txt','w',encoding='utf-8',newline='\n').write('\n'.join(sorted(T))+'\n'); print('書いた')
