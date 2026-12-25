"""#40 作画者の抜け層(はたらく細胞BLACK型): 頁の著者欄に、本の記載(NDL手元全件)で描いた人とされる名前が居ない頁を出す(読むだけ)。
出力 = docs/production-diagnostics/author-missing-artist.tsv(ORIG_ONLY=著者欄が原作者だけ ★芯 / MISMATCH=居ない人が著者欄に居る / PARTIAL=一部の人の抜け)"""
import json,re,gzip,os,sys,collections
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from _author_match_lib import nn,rd,D
from concurrent.futures import ProcessPoolExecutor
RO=re.compile(r'(原作|原案|脚本|脚色|構成|シナリオ|監修|編|訳|キャラクター|協力|企画|制作|製作|プロデュース|校閲|解説|写真|文|監督|設定|翻案|線画|デザイン|カラー|ワーク|取材|指導|プロット|ネーム|イラスト|他作|^作$)')
MA=re.compile(r'(漫画|マンガ|まんが|作画|コミック|著|画$|画\]|絵|作$)')
def parse(dc):
    r=[]
    for part in dc.split(' / '):
        m=re.match(r'(.+?)(?:\s+([^\s]+|\[[^\]]*\]))?$',part.strip())
        if not m: continue
        names,role=m[1],m[2] or '著'
        if m[2] and not (RO.search(role) or MA.search(role)): names,role=part,'著'
        for n in re.split(r',\s*',names):
            n=re.sub(r'\[ほか\]|\[他\]| 他$|\[|\]','',n).strip()
            if n: r.append((n,'main' if MA.search(role) and not re.search('原作|原案|監修|編|訳',role) else 'sub',role))
    return r
if __name__=='__main__':
    fs=[f for f in os.listdir(D) if f.endswith('.yml')]
    with ProcessPoolExecutor(8) as ex: pages=[p for c in ex.map(rd,[fs[i::32] for i in range(32)]) for p in c]
    want=collections.defaultdict(list)
    for n,p in enumerate(pages):
        for i in p[3]: want[i].append(n)
    rx=re.compile(r'97[89]\d{10}'); dcs=collections.defaultdict(list); AU=collections.defaultdict(set); RK=collections.defaultdict(collections.Counter)
    for l in gzip.open('.cache/ndl-dump/all.jsonl.gz','rt',encoding='utf-8'):
        i=l.find('"isbn"')
        for x in set(rx.findall(l[i:i+200])):
            if x in want:
                o=json.loads(l)
                for n in want[x]: dcs[n].append(' / '.join(o['dc_creator'])); AU[n]|={nn(c['name']) for c in o['creators']}
    ra=re.compile(r'"author": ?"([^"]*)"')
    for l in open('.cache/rakuten-isbn-delta.jsonl',encoding='utf-8'):
        m=rx.search(l[:60])
        if m and m[0] in want:
            a=ra.search(l)
            if a and a[1]:
                for n in want[m[0]]: RK[n][a[1]]+=1
    out=[]
    for n,(s,t,A,I) in enumerate(pages):
        L=[d for d in dcs[n] if d.strip()]
        if not L or any('ほか' in d for d in L): continue
        mc=collections.Counter(); 
        for d in L:
            for nm in {x[0] for x in parse(d) if x[1]=='main'}: mc[nm]+=1
        ev=nn(' '.join(L)+' '.join(RK[n])); pg={nn(a[0]) for a in A if nn(a[0])}
        miss=[(k,v) for k,v in mc.items() if v>=max(1,len(L)*.3) and len(nn(k))>0 and not any(nn(k)==p or (len(nn(k))>2 and (nn(k) in p or p in nn(k)) and len(p)>2) for p in pg)]
        extra=[(a,r,w) for a,r,w in A if nn(a) and nn(a) not in ev and nn(a) not in AU[n]]
        alias=sum(1 for p in pg if p in AU[n] and p not in ev)
        if len(miss)<=alias or len(miss)>4: continue
        sub={nn(x[0]) for d in L for x in parse(d) if x[1]=='sub'}; mainn={nn(x[0]) for d in L for x in parse(d) if x[1]=='main'}
        oo=bool(pg) and all(p in sub and p not in mainn for p in pg)
        out.append({'cls':'ORIG_ONLY' if oo else 'MISMATCH' if extra else 'PARTIAL','src':s,'title':t,'n':len(I),'A':A,'miss':miss,'extra':extra,'type':'取り違え' if extra else '作画者の抜け','dc':collections.Counter(L).most_common(4),'rk':RK[n].most_common(3)})
    json.dump(out,open('.cache/auswap.json','w',encoding='utf-8'),ensure_ascii=False)
    T='docs/production-diagnostics/author-missing-artist.tsv'; rk={'ORIG_ONLY':0,'MISMATCH':1,'PARTIAL':2}
    with open(T,'w',encoding='utf-8',newline='\n') as f:
        f.write('class\tsrc\ttitle\tpage_authors\tmissing\tndl\trakuten\tvols\n')
        for o in sorted(out,key=lambda o:(rk[o['cls']],o['src'])):
            f.write('\t'.join(re.sub(r'[\t\n]',' ',str(x)) for x in (o['cls'],o['src'],o['title'],','.join(a[0] for a in o['A']),','.join(f'{k}({v})' for k,v in o['miss']),o['dc'][0][0],o['rk'][0][0] if o['rk'] else '',o['n']))+'\n')
    c=collections.Counter(o['cls'] for o in out); print('作画者の抜け:',' / '.join(f'{k} {c[k]}' for k in rk),'→',T)
    if '-v' not in sys.argv: sys.exit(0)
    print(len(out),collections.Counter(o['type'] for o in out))
    for ty in('取り違え','作画者の抜け'):
        print('==',ty)
        for o in [o for o in out if o['type']==ty][:400 if ty=='取り違え' else 70]:
            print(o['title'][:16],'|',','.join(a[0] for a in o['A'][:4]),'|消',','.join(e[0] for e in o['extra'][:3]),'|足',','.join(f'{k}{v}' for k,v in o['miss']),'|',o['dc'][0][0][:60],f"{o['dc'][0][1]}/{o['n']}")
