import yaml,sys,pickle,collections,csv,io
from concurrent.futures import ProcessPoolExecutor
L=getattr(yaml,'CSafeLoader',yaml.SafeLoader)
def ld(s): return s,yaml.load(io.open(f'.cache/fix1228/before5/{s}.yml',encoding='utf-8'),Loader=L),yaml.load(io.open(f'data/manga.v2/{s}.yml',encoding='utf-8'),Loader=L)
def fi(e): return next((str(v['isbn13']) for v in e['volumes'] if v.get('isbn13')),None)
def main():
    st=[x for x in open(sys.argv[1]).read().split()]; hand=set(open('.cache/fix1228/hand.txt').read().split())
    lab={r['isbn13']:(r['label'] or None) for r in csv.DictReader(io.open('data/seeds/edition-label-fix.tsv',encoding='utf-8',newline=''),delimiter='\t')}
    bl={x[0] for x in pickle.load(open('.cache/fix1228/st5.pkl','rb'))[1]}
    with ProcessPoolExecutor(6) as ex: D=list(ex.map(ld,st,chunksize=40))
    c=collections.Counter(); im=[]; ot=collections.defaultdict(list); pb=collections.Counter(); miss=[]
    for s,b,a in D:
        for e in a['editions']:
            i=fi(e)
            if i in lab: 
                ok=(e.get('imprint') or None)==lab[i]; c['表のとおり' if ok else '表と違う']+=1
                if not ok: miss.append((s,e.get('label'),e.get('imprint'),lab[i]))
        if s in hand: c['個別の頁']+=1; continue
        vb=[(e['type'],e.get('label'),[(v.get('number'),v.get('isbn13'),v.get('release_date'),v.get('cover_url')) for v in e['volumes']]) for e in b['editions']]
        va=[(e['type'],e.get('label'),[(v.get('number'),v.get('isbn13'),v.get('release_date'),v.get('cover_url')) for v in e['volumes']]) for e in a['editions']]
        if vb!=va:
            ot['巻・版'].append((s,[(x[0],x[1],len(x[2])) for x in vb],[(x[0],x[1],len(x[2])) for x in va],[z for x,y in zip(vb,va) for z in y[2] if z not in x[2]][:3]))
        elif len(b['editions'])==len(a['editions']):
            for x,y in zip(b['editions'],a['editions']):
                if x.get('imprint')!=y.get('imprint') and fi(y) not in lab: im.append((s,y.get('label'),x.get('imprint'),y.get('imprint')))
                if x.get('publisher')!=y.get('publisher'): pb[(x.get('publisher'),y.get('publisher'))]+=1
        for k in sorted(set(a)|set(b)):
            if k in('editions','updated_at','generated_at'): continue
            if a.get(k)!=b.get(k): ot[k].append((s,b.get(k),a.get(k)))
    print(len(D),dict(c)); print('表と違う',miss[:20]); print('表に無い版のレーベル変化',len(im)); [print('  ',x) for x in im[:40]]
    print('版の社の変化',pb.most_common(40))
    for k,v in ot.items(): print('##',k,len(v)); [print('   ',str(x)[:330]) for x in v[:int(sys.argv[2]) if len(sys.argv)>2 else 25]]
if __name__=='__main__': main()
