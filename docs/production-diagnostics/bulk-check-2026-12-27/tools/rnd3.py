from base import *
P=L('pages.pkl'); RK=L('rk.pkl'); ND=L('ndl.pkl'); K=sorted(P); random.seed(1227); old=set(random.sample(K,60)); random.seed(90210); old|=set(random.sample(K,44)); random.seed(int(sys.argv[1])); S=[x for x in random.sample(K,46) if x not in old][:40]
if len(sys.argv)>2:
    M=L('S.pkl')
    for n,f in enumerate(S,1):
        m=[k for k,v in M.items() if P[f]['slug'] in v]
        if m: print(n,P[f]['title'][:20],m)
    sys.exit()
for n,f in enumerate(S,1):
    d=P[f]; V=list(vols(d)); i=[str(v['isbn13']) for _,e,v in V if v.get('isbn13')]
    r=next((RK[x] for x in i if x in RK),None); q=next((ND[x] for x in i if x in ND),None); cap=next((RK[x][11] for x in i if x in RK and RK[x][11]),'')
    ed='/'.join(f"{e['label'][:2]}{len(e['volumes'])}[{e.get('publisher')}·{e.get('imprint')}·{str(e['volumes'][0].get('release_date'))[:7]}]" for e in d['editions'])
    print(f"{n}. {d['title'][:46]}｜{d['title_kana'][:44]}｜{'・'.join(a['name']+('' if a.get('kana') else '(よみ無)') for a in d['authors'])}｜原:{'・'.join(a['name'] for a in d.get('original_authors') or [])}｜{d.get('demographic')}/{d['year_started']}-{d['year_ended']}/{d['status'][:4]}｜{','.join(d.get('genres') or [])}｜{ed[:130]}｜{(d.get('synopsis') or d.get('catch') or '')[:95]}")
    a=f"{r[0][:34]}/{r[1].replace(' ','')[:34]}/{r[5][:40]}/{r[7]} {r[9]}/{r[3][:18]}" if r else ''
    b=f"{q[0][:30]}/{q[1].replace(' ','')[:30]}/{' '.join(q[6])[:60]}/{' '.join(q[4])[:20]}" if q else ''
    print('   楽',a,'｜',cap[:85].replace('\n',' ')); print('   国',b) if b else None
