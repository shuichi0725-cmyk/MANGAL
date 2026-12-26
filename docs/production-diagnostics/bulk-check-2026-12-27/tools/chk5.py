from chk import *
RO='原作|原案|原著|漫画|作画|脚本|監修|構成|企画|協力|シナリオ|ストーリー|キャラクター原案|キャラクターデザイン|まんが|マンガ|編集|翻訳|絵コンテ|制作|提供|料理|資料|原画|ネーム|イラスト|挿絵|著者|共著|編著|医療|取材|解説|コミカライズ|コミック|劇画'
def split(x):
    y=re.sub(r'[\[\]]','',unicodedata.normalize('NFKC',x)).strip(); m=re.search(r'\s+([^\s]{1,14})$',y) if re.search(r'\s+(?:'+RO+r'|著|作|画|絵|編|文|訳|ほか|他|・|,|、)+$',y) else None
    if m: ro=m[1]; nm=y[:m.start()]
    else:
        m=re.search(r'((?:'+RO+r')(?:[・,、](?:'+RO+r'|著|作|画|編))*(?:ほか|他)?)$',y); ro=m[1] if m else ''; nm=y[:m.start()] if m else y
    return [(z.strip(),ro) for z in re.split(r'[,，/／;；、]',nm) if z.strip()]
MAIN=re.compile('原作|原案|漫画|作画|脚本|シナリオ|まんが|マンガ|コミカライズ|劇画|ストーリー|^著$|^作$|^画$|共著|^$')
SUB=re.compile('キャラクター|監修|協力|構成|編|訳|イラスト|原画|企画|制作|提供|料理|資料|取材|解説|医療|デザイン|挿絵|ネーム|ほか|他')
def miss():
    A=alias(); o=[]; an=[]; C=collections.Counter()
    for f,d in P.items():
        L_=(d.get('authors') or [])+(d.get('original_authors') or [])+(d.get('credits') or []); pe=set(); pk=set()
        for a in L_: pe|={man(a['name'])}|A.get(man(a['name']),set()); pk.add(kn(re.sub('マンガカ$','',a.get('kana') or '')))
        pk.discard(''); lat=any(re.fullmatch(r"[A-Za-z .,'\-]+",a['name']) for a in L_); c=collections.Counter(); rl={}; nb=0; many=0; aw=0; ex=None; nn=0
        for ei,e,v in vols(d):
            i=str(v.get('isbn13') or ''); r=RK.get(i); q=ND.get(i)
            if q:
                S=[z for x in q[6] for z in split(x)]; nn+=1; au=[z for z,ro in S if not SUB.search(ro)]
                if len(au)>=5: many+=1; ex=ex or (i,' ; '.join(q[6])[:160])
            if (r and re.search('アンソロジ|オムニバス|競作|編集部',r[5]+r[0]+r[2])) or (q and re.search('アンソロジ|オムニバス|競作|傑作選|編集部編',q[0]+' '.join(q[2]+q[3]+q[4]+q[6]))): aw+=1; ex=ex or (i,(r[0]+'/'+r[5]) if r else q[0]+' '+' ; '.join(q[6])[:120])
            if not(r and q): continue
            nb+=1; R=rknames(r); kk={man(''.join(x.split(',')[:2])):kn(''.join(k.split(',')[:2])) for x,k in q[5]}
            for z,ro in S:
                n=man(z)
                if not n or not any(n==y or (len(n)>2 and len(y)>2 and (n in y or y in n)) for y in R): continue
                if n in pe or any(len(n)>1 and len(y)>1 and (n in y or y in n) for y in pe) or kk.get(n) in pk: continue
                c[z]+=1; rl[z]=ro
        n1=len({man(a['name']) for a in (d.get('authors') or [])})
        if nn and (many>=max(1,nn*.5) or aw>=max(1,sum(1 for _ in vols(d))*.5)): an.append((d['slug'],d['title'],'・'.join(a['name'] for a in L_)[:80],n1,sum(1 for _ in vols(d)),'作者が5人以上' if many>=max(1,nn*.5) else '',"言葉" if aw else '',ex[1],ex[0],d['editions'][0].get('publisher')))
        for z,k in c.items():
            if k<max(1,nb*.8): continue
            ro=rl[z]; t='外国の名前' if lat else '原作者' if re.search('原作|原著|脚本|シナリオ|ストーリー|^文$',ro) and not re.search('協力|監修$',ro) else '原案' if re.search('原案',ro) and not re.search('キャラクター',ro) else '描いた人・著者' if MAIN.search(ro) and not SUB.search(ro) else 'そのほか('+('キャラクター原案' if 'キャラ' in ro else '監修・協力など')+')'
            C[t]+=1; o.append((d['slug'],d['title'],z,ro,t,k,nb,'・'.join(a['name'] for a in L_)[:80]))
    w('作者_足りない人2',o,['slug','題','足りない人','役','型','巻','比べた巻','頁の作者']); w('範囲_寄せ集め',an,['slug','題','頁の作者','人数','巻','5人以上','言葉','資料','ISBN','社']); print(C,'頁',{t:len({r[0] for r in o if r[4]==t}) for t in C}); print('寄せ集め',collections.Counter((r[5],r[6],'1人だけ' if r[3]<=1 else '2〜4人' if r[3]<5 else '5人以上') for r in an))
def kana2():
    a=[];b=[];g=[];pb=[]; C=collections.Counter()
    for f,d in P.items():
        t=d['title']; k=d['title_kana']; V=list(vols(d)); r=next((RK[str(v['isbn13'])] for _,e,v in V if str(v.get('isbn13')) in RK),None)
        # 助詞の書き方
        if re.search('[一-鿿ァ-ヶ]は[一-鿿ァ-ヶ、]',t): C['は:'+('ワ' if 'ハ' not in k and 'ワ' in k else 'ハ')]+=1
        if re.search('[一-鿿ァ-ヶ]を[一-鿿ァ-ヶ、]',t):
            x='ヲ' if 'ヲ' in k else 'オ'; C['を:'+x]+=1
            if x=='オ': b.append((d['slug'],t,k))
        if '私' in t and 'ワタクシ' in k:
            x=unicodedata.normalize('NFKC',r[1]).replace(' ','') if r else ''; a.append((d['slug'],t,k,x,'楽天はワタシ' if 'ワタシ' in x or 'アタシ' in x else '楽天もワタクシ' if 'ワタクシ' in x else '楽天になし'))
        elif '私' in t: C['私:'+('ワタシ' if 'ワタシ' in k else 'アタシ' if 'アタシ' in k else 'ほか')]+=1
        if re.search('[〔〕〓]|\\?\\?',t) or any(re.search('[〔〕〓]',x['name']) for x in d['authors']): g.append((d['slug'],t,'・'.join(x['name'] for x in d['authors'])))
        # 絵本・小説・画集
        q=[ND[str(v['isbn13'])] for _,e,v in V if str(v.get('isbn13')) in ND]; R=[RK[str(v['isbn13'])] for _,e,v in V if str(v.get('isbn13')) in RK]
        if (q or R) and not any(x.startswith(('ndlc/Y84','ndlc/Y16','ndlc/KC486')) or '726.1' in x for y in q for x in y[10]) and not any(y[10].startswith('001001') for y in R):
            cl=' '.join(sorted({x for y in q for x in y[10]})); ge={y[10][:6] for y in R}; sz={y[8] for y in R}
            if cl or ge&{'001003','001008','001009','001010','001011','001012','001004','001006','001007','001005','001013'} or sz&{'絵本','図鑑','事・辞典','カセット、ＣＤ等'}: pb.append((d['slug'],t,'・'.join(x['name'] for x in d['authors'])[:50],len(V),cl,'/'.join(ge),'/'.join(sz),(R[0][0]+'／'+R[0][3])if R else q[0][0]+'／'+' '.join(q[0][4]),(R[0][11][:80] if R else ''),V[0][2].get('isbn13'),d['editions'][0].get('publisher')))
    w('よみ_私',a,['slug','題','よみ','楽天','型']); w('よみ_を=オ',b,['slug','題','よみ']); w('題_かっこの字',g,['slug','題','作者']); w('範囲_漫画でない疑い2',pb,['slug','題','作者','巻','国会の分類','楽天の棚','大きさ','資料','紹介','ISBN','社']); print(C,collections.Counter(x[4] for x in a))
if __name__=='__main__': globals()[sys.argv[1]]()
