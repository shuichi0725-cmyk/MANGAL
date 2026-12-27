# 出版社の番号は 978-4 の後の桁数が決まっている(00-19=2桁, 200-699=3, 7000-8499=4, 85000-89999=5, 900000-949999=6, 9500000-9999999=7)
# その桁ちょうどの番号だけで社名を引いたら、全ページの版の社名がどう変わるか(書かない)
import sys,types,os,collections,pickle
sys.argv=['x']; sys.path.insert(0,'scripts'); sys.path.insert(0,'.cache/bulk27')
p=os.path.abspath('scripts/_promote-bulk-v2.py'); src=open(p,encoding='utf-8').read()
src=src.replace('    global _PREFIX_PUB\n','    global _PREFIX_PUB, _PREFIX_RATIO\n')
pm=types.ModuleType('pm'); pm.__file__=p; sys.modules['pm']=pm; exec(compile(src,p,'exec'),pm.__dict__)
pm._load_pub_resolver(); T,Rr=pm._PREFIX_PUB,pm._PREFIX_RATIO
def code(i):
    b=i[4:]
    n=2 if b[:2]<'20' else 3 if b[:3]<'700' else 4 if b[:4]<'8500' else 5 if b[:5]<'90000' else 6 if b[:6]<'950000' else 7
    return b[:n]
def exact(i,t=0.6):
    c=code(i); return (T[c],round(Rr[c],2)) if c in T and Rr[c]>=t else None
import base as B
P=B.L('pages.pkl'); st=[l.strip() for l in open('.cache/fix1228/stems3.txt',encoding='utf-8') if l.strip()]
import yaml,io
L=getattr(yaml,'CSafeLoader',yaml.SafeLoader)
for s in st: P[s+'.yml']=yaml.load(io.open(f'data/manga.v2/{s}.yml',encoding='utf-8'),Loader=L)
pm._PREFIX_RATIO={}; blank=[]; mix=collections.Counter(); ex=[]
for f,d in P.items():
    for e in d['editions']:
        c=collections.Counter(); r=[]
        for v in e['volumes']:
            i=pm._to_isbn13(v.get('isbn13')) if v.get('isbn13') else None
            if i and i.startswith('9784') and not pm._ISBN2PUB.get(i):
                q=exact(i)
                if q: c[q[0]]+=1; r.append(q[1])
        now=e.get('publisher')
        if not now and c: blank.append((f[:-4],e['type'],e.get('label'),e.get('imprint'),c.most_common(2),min(r),len(e['volumes'])))
        elif now and c:
            y=c.most_common(1)[0][0]; mix['同じ' if y==now else '違う']+=1
            if y!=now: ex.append((now,y))
print('今 空の版で引ける物',len(blank)); 
for b in blank: print('  ',b)
print(mix); print(collections.Counter(ex).most_common(60))
