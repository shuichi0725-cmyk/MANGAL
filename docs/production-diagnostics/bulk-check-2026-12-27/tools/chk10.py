from chk import *
from multiprocessing import Pool
KJ='一-鿿々'; N1='0-9一二三四五六七八九十百千万数何両'
AFT=r'(?=[はがをとにのもへ、。」）)!！?？・…—\-〜~\s]|さん|くん|ちゃん|君|様|さま|たち|先輩|先生|殿|$)'
X_=re.compile(f'(?<![{KJ}])([{KJ}]{{2,5}}){AFT}'); O2=lambda s:unicodedata.normalize('NFKC',s).translate(OLD)
def near(x,y):
    if len(x)!=len(y) or x==y: return False
    s=sum(a==b for a,b in zip(x,y)); return s>=(1 if len(x)<=3 else 2)
def job(chunk):
    from janome.tokenizer import Tokenizer
    t=Tokenizer(); out=[]
    def nm(sent,x):
        i=sent.find(x)
        if i<0: return 0
        a=max(0,i-8); s=sent[a:i+len(x)+8]; i-=a; p=0; K=[]; ok=True
        for k in t.tokenize(s):
            q=p+len(k.surface)
            if q>i and p<i+len(x):
                K.append(k); ok&=(p>=i and q<=i+len(x))
            p=q
        if not ok or not K: return 0
        pos=[k.part_of_speech for k in K]
        if any('人名' in z for z in pos): return 2
        if len(K)>1 and all(len(k.surface)==1 for k in K) and not any(z.startswith(('名詞,接尾','名詞,数','動詞','副詞','接頭')) for z in pos): return 1
        return 0
    memo={}
    def rd(x):
        if x not in memo:
            K=list(t.tokenize(x)); memo[x]=''.join(k.reading for k in K) if K and all(k.reading not in('*','') for k in K) and any('人名' in k.part_of_speech for k in K) else ''
        return memo[x]
    for slug,title,S,T,au in chunk:
        S=O2(S); T=O2(T); A=O2(''.join(au)+title); hit=[]
        XS=[x for x in dict.fromkeys(X_.findall(S)) if x not in T and x not in A and not re.search(f'[{N1}]',x[0])]
        if not XS: continue
        YS=[y for y in dict.fromkeys(X_.findall(T)) if y not in S]
        for x in XS:
            c=[y for y in YS if near(x,y)]
            if not c:
                rx=rd(x)
                c=[y for y in YS if len(rx)>=3 and rd(y)==rx] if rx else []
            if not c: continue
            sx=next(z for z in re.split('[。！？!?\n]',S) if x in z) if any(x in z for z in re.split('[。！？!?\n]',S)) else S
            n=nm(sx,x)
            if n<2 and any(z.endswith(x) and len(z)>len(x) and any('人名' in k.part_of_speech for k in [*t.tokenize(z),*t.tokenize(z[:-len(x)])]) for z in re.findall(f'[{KJ}]{{3,6}}',S)): n=2
            if not n: continue
            for y in c:
                sy=next((z for z in re.split('[。！？!?\n]',T) if y in z),''); m=nm(sy,y) or (1 if re.search('(・|[ァ-ヶー]{2}|年生|少年|少女|高校生|の)'+y+'(は|が|を|と|に|の|も)',sy) and n==2 else 0)
                if m and n+m>=3: hit.append((x,y,n+m)); break
        if hit: out.append((slug,title,' ・ '.join(f'{x}→{y}' for x,y,_ in hit[:4]),len(hit),max(h[2] for h in hit),S[:120],T[:200]))
    return out
def main():
    J=[]
    for f,d in P.items():
        S=((d.get('synopsis') or '')+' '+(d.get('catch') or '')).strip()
        if not S: continue
        T=' '.join((RK.get(str(v.get('isbn13') or '')) or ['']*12)[11] for _,e,v in vols(d)); T=re.sub(r'\s+',' ',T).strip()
        if len(T)<20: continue
        J.append((d['slug'],d['title'],S,T,[a['name'] for a in (d.get('authors') or [])+(d.get('original_authors') or [])]))
    C=[J[i::60] for i in range(60)]
    with Pool(8) as p: R=[r for x in p.imap_unordered(job,C) for r in x]
    w('あらすじ_名前の字ちがい2',R,['slug','題','あらすじ→紹介文','数','強さ','あらすじ','紹介文']); L_={r[0] for r in R}; print('ひなたま' , any(P[f]['title']=='ひなたま' and P[f]['slug'] in L_ for f in P)); print('比べた頁',len(J),collections.Counter(r[4] for r in R))
if __name__=='__main__': main()
