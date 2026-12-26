import sys,random,csv,io
sys.stdout.reconfigure(encoding='utf-8'); random.seed(27)
n,k=sys.argv[1],int(sys.argv[2]); cond=sys.argv[3] if len(sys.argv)>3 else ''; cols=[int(x) for x in sys.argv[4].split(',')] if len(sys.argv)>4 else None; W=int(sys.argv[5]) if len(sys.argv)>5 else 44
R=[l.rstrip('\n').split('\t') for l in io.open(f'out/{n}.tsv',encoding='utf-8')]; H,R=R[0],R[1:]
if cond: R=[r for r in R if eval(cond)]
seen=set(); random.shuffle(R); o=[]
for r in R:
    if r[0] in seen: continue
    seen.add(r[0]); o.append(r)
print(f'## {n} {cond} {len(R)}行 {len(seen)}頁'); 
for r in o[:k]: print(' | '.join(str(x)[:W] for x in ([r[c] for c in cols] if cols else r)))
