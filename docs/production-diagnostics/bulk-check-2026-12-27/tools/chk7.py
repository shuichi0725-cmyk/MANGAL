from chk import *
import difflib
def lev(a,b,m=3):
    if abs(len(a)-len(b))>m: return 9
    p=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        q=[i]
        for j,y in enumerate(b,1): q.append(min(p[j]+1,q[-1]+1,p[j-1]+(x!=y)))
        p=q
    return p[-1]
def main():
    A=alias(); bad=[]; mild=[]; ti=[]; na=[]; C=collections.Counter()
    for f,d in P.items():
        V=list(vols(d)); k0=d['title_kana']; T=nz(d['title']); fm=bool(re.search(r'[|=]|[一-鿿]',k0)) ; K=kn(k0); a=collections.Counter(); b=collections.Counter(); tt=collections.Counter(); n2=0; ex=None
        L_=(d.get('authors') or [])+(d.get('original_authors') or []); cn=collections.Counter(); nn=0
        for ei,e,v in V:
            i=str(v.get('isbn13') or ''); r=RK.get(i); q=ND.get(i)
            if q and nz(re.split(' : ',q[0])[0])==T: a[kn(q[1].split(' : ')[0])]+=1
            if r and nz(base(r[0]))==T: b[re.sub(r'(ダイ|VOL)?[0-9]+(カン)?$','',kn(r[1]))]+=1
            if r and q:
                x=nz(base(r[0])); y=nz(re.split(' : ',q[0])[0]); n2+=1
                if x==y: tt[x]+=1; ex=ex or (r[0],q[0],i)
                nn+=1
                for z in rknames(r)&ndlnames(q): cn[z]+=1
        a.pop('',0); b.pop('',0); x=a.most_common(1)[0][0] if a else ''; y=b.most_common(1)[0][0] if b else ''; S=[z for z in (x,y) if z]
        if S and re.search('[ア-ン]',''.join(S)) and not fm and re.search('[ァ-ヺ]',k0) and not re.search('[A-Za-z0-9]',unicodedata.normalize('NFKC',k0)):
            S=[z for z in S if not re.search('[A-Z0-9]',z)]
            if S and K not in a and K not in b:
                sim=max(difflib.SequenceMatcher(None,K,z).ratio() for z in S); pre=any(z.startswith(K) or K.startswith(z) for z in S)
                kind='2つとも' if x and x==y else '割れる' if len(S)==2 else '国会だけ' if x else '楽天だけ'
                (bad if sim<.55 and not pre else mild).append((d['slug'],d['title'],k0,x,y,kind,round(sim,2),pre))
        if tt and T not in tt:
            z,c=tt.most_common(1)[0]
            if c>=max(1,n2*.6) and len(T)>=3:
                D=lev(T,z)
                if D<=2 and nz(d['title']+(d.get('subtitle') or ''))!=z: ti.append((d['slug'],d['title'],ex[0],ex[1],D,ex[2],k0))
        pe=[man(p['name']) for p in L_]; al=set(pe)
        for p in pe: al|=A.get(p,set())
        for z,c in cn.items():
            if z in al or c<max(1,nn*.8): continue
            for p,o in zip(pe,L_):
                if p in cn or len(p)<3: continue
                if lev(p,z)<=(1 if len(p)<5 else 2) and p!=z: na.append((d['slug'],d['title'],o['name'],z,c,nn,o.get('kana')))
    w('よみ_別の言葉',bad,['slug','題','よみ','国会','楽天','確かさ','似ている度','前方一致']); w('よみ_少しちがう',mild,['slug','題','よみ','国会','楽天','確かさ','似ている度','前方一致']); w('題_誤字の疑い',ti,['slug','題','楽天','国会','ちがう字数','ISBN','よみ']); w('作者_誤字の疑い',na,['slug','題','頁の名前','資料の名前','巻','比べた巻','よみ'])
    print(collections.Counter(r[5] for r in bad),collections.Counter((r[5],r[7]) for r in mild),'誤字の人',len({(r[2],r[3]) for r in na}))
if __name__=='__main__': main()
