import yaml,io,sys
L=getattr(yaml,'CSafeLoader',yaml.SafeLoader); hand=set(open('.cache/fix1228/hand.txt').read().split())
from concurrent.futures import ProcessPoolExecutor
def ld(s): return s,yaml.load(io.open(f'.cache/fix1228/before5/{s}.yml',encoding='utf-8'),Loader=L),yaml.load(io.open(f'data/manga.v2/{s}.yml',encoding='utf-8'),Loader=L)
if __name__=='__main__':
    st=open('.cache/fix1228/all5.txt').read().split()
    with ProcessPoolExecutor(6) as ex: D=list(ex.map(ld,st,chunksize=60))
    im=lambda d:' / '.join(f"{e.get('imprint')}" for e in d['editions'])
    for k in ('magazine','demographic','genres','publisher'):
        X=[(s,b,a) for s,b,a in D if a.get(k)!=b.get(k) and s not in hand]
        print('##',k,len(X))
        for s,b,a in X:
            p,q=b.get(k),a.get(k)
            if k=='genres': p,q='減 '+','.join(set(p)-set(q)),'増 '+','.join(set(q)-set(p))
            print('  ',s,'|',a['title'][:18],'|',a['authors'][0]['name'] if a['authors'] else '','|',a['year_started'],'|',p,'→',q,'| 雑誌',b.get('magazine'),'→',a.get('magazine'),'| 読者',b.get('demographic'),'→',a.get('demographic'),'|',im(b)[:70],'→',im(a)[:70])
