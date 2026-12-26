from chk import *
G={'shounen':'m','seinen':'m','shoujo':'f','josei':'f','kodomo':'k'}; JA={'shounen':'少年','seinen':'青年','shoujo':'少女','josei':'女性','kodomo':'子ども',None:'空'}
def main():
    a=[]; b=[]; c=[]; own=collections.defaultdict(collections.Counter)
    for f,d in P.items():
        for k in {nz(e.get('imprint') or '') for e in d['editions']}-{''}: own[k][d.get('demographic')]+=1
    for f,d in P.items():
        T=nz(d['title']); V=list(vols(d)); n=0; X=collections.Counter(); ex={}
        for ei,e,v in V:
            i=str(v.get('isbn13') or ''); r=RK.get(i); q=ND.get(i)
            if not(r and q): continue
            x=nz(base(r[0])); y=nz(re.split(' : ',q[0])[0]); n+=1
            if x==y and x!=T and x.endswith(T) and len(x)>=len(T)+2 and len(T)>=2: X[x]+=1; ex.setdefault(x,(r[0],q[0],i))
        if X:
            z,m=X.most_common(1)[0]
            if m>=max(1,n*.6): a.append((d['slug'],d['title'],ex[z][0],ex[z][1],f'{m}/{n}',ex[z][2],d['title_kana']))
        g=d.get('demographic'); k=nz(d['editions'][0].get('imprint') or '') if d['editions'] else ''
        if g and k:
            C=own[k]; n=sum(v for x,v in C.items() if x)
            if n>=20:
                q,m=[(x,v) for x,v in C.most_common() if x][0]
                male=sum(v for x,v in C.items() if G.get(x)=='m'); fem=sum(v for x,v in C.items() if G.get(x)=='f'); kid=C['kodomo']
                rev=(G[g]=='f' and male>=.85*n) or (G[g]=='m' and fem>=.85*n)
                if rev: q=max((x for x in C if x and G[x]==('m' if G[g]=='f' else 'f')),key=lambda x:C[x]); m=male if G[g]=='f' else fem
                if rev or (q!=g and m>=.85*n): b.append((d['slug'],d['title'],JA[g],JA[q],f'{m}/{n}',d['editions'][0]['imprint'],d.get('magazine') or '','男女が逆' if rev else '子どもと大人' if 'k' in (G[q],G[g]) else '年ごろ'))
        R=[RK[str(v['isbn13'])] for _,e,v in V if str(v.get('isbn13')) in RK]; Q=[ND[str(v['isbn13'])] for _,e,v in V if str(v.get('isbn13')) in ND]
        tx=' '.join(y[0]+' '+y[2]+' '+y[3]+' '+y[11][:200] for y in R[:2])+' '+' '.join(y[0]+' '+' '.join(y[3]+y[4]) for y in Q[:2])+' '+d['title']; ty=re.sub('漫画集|まんが集|マンガ集|劇画集|企画集|4コマ画集','',tx)
        mm=re.search('原画集|画集|イラスト集|イラストブック|イラストレーションズ|アートワークス|art ?works|ポストカードブック|ぬりえ|塗り絵|複製原画|ビジュアルブック|設定資料集|扉絵',ty,re.I)
        if mm and len(V)<=4 and (R or Q): c.append((d['slug'],d['title'],'・'.join(x['name'] for x in d['authors'])[:40],len(V),mm[0],'題' if re.search(re.escape(mm[0]),' '.join(y[0]+' '+y[3] for y in R)+' '.join(y[0]+' '.join(y[4]) for y in Q)+d['title'],re.I) else '紹介文だけ',(R[0][0]+'／'+R[0][3]) if R else Q[0][0],' '.join(Q[0][10]) if Q else ''))
    w('題_前が落ちている',a,['slug','題','楽天','国会','巻','ISBN','よみ']); w('対象読者_レーベルの多数とちがう',b,['slug','題','頁','多数','割合','レーベル','連載誌','型']); w('範囲_画集2',c,['slug','題','作者','巻','言葉','どこ','楽天','分類'])
    print(collections.Counter(r[7] for r in b),collections.Counter(r[5] for r in c))
if __name__=='__main__': main()
