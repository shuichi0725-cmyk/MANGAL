from chk import *
SM=str.maketrans('ッャュョァィゥェォ','ツヤユヨアイウエオ')
def main():
    a=[];b=[];g=[]; C=collections.Counter()
    for f,d in P.items():
        t=d['title']; k=d['title_kana']; V=list(vols(d)); R=[RK[str(v['isbn13'])] for _,e,v in V if str(v.get('isbn13')) in RK]; Q=[ND[str(v['isbn13'])] for _,e,v in V if str(v.get('isbn13')) in ND]
        # 小さい字が大きい字のまま: 題のカタカナで見る + 国会のよみで見る
        big_=False
        for w_ in re.findall('[ァ-ヺー]{2,}',unicodedata.normalize('NFKC',t)):
            if re.search('[ッャュョァィゥェォ]',w_) and w_ not in k and w_.translate(SM) in k: big_=True
        if not big_ and Q:
            q=re.sub(r'\s','',unicodedata.normalize('NFKC',Q[0][1])); 
            if q and re.search('[ッャュョ]',q) and q.replace('ワ','ハ').replace('オ','ヲ')!=k.replace('ワ','ハ').replace('オ','ヲ') and q.translate(SM).replace('ワ','ハ').replace('オ','ヲ')==k.translate(SM).replace('ワ','ハ').replace('オ','ヲ') and len(re.findall('[ッャュョ]',k))<len(re.findall('[ッャュョ]',q)): big_=True
        if big_: a.append((d['slug'],t,k,Q[0][1] if Q else ''))
        # 画集・設定資料
        tx=' '.join(y[0]+' '+y[2]+' '+y[3]+' '+y[4] for y in R)+' '+' '.join(y[0]+' '+' '.join(y[3]+y[4]) for y in Q)
        m=re.search('画集|原画集|イラスト集|イラストブック|イラストレーション|アートワーク|art ?works?|設定資料|ポストカード|塗り絵|ぬりえ|カレンダー|複製原画|原画|ファンブック|ガイドブック|公式ガイド|キャラクターブック|ビジュアルブック|完全ガイド|読本|攻略|図鑑|事典|資料集|シナリオ集|語録|名言',tx+' '+t,re.I)
        if m and (R or Q): g.append((d['slug'],t,'・'.join(x['name'] for x in d['authors'])[:40],len(V),m[0],(R[0][0]+'／'+R[0][3]) if R else Q[0][0]+'／'+' '.join(Q[0][4]),(R[0][8] if R else ''),(R[0][11][:90] if R else ''),' '.join(Q[0][10]) if Q else ''))
        # レーベル
        for e in d['editions']:
            im=nz(e.get('imprint'));
            if not im or not re.search('[ぁ-ん一-鿿]',im): continue
            n=0; bad=0; ex=None
            for v in e['volumes']:
                r=RK.get(str(v.get('isbn13'))); q=ND.get(str(v.get('isbn13')))
                if not(r and q and r[3] and q[4]): continue
                x=nz(r[3]); y=nz(re.sub(r';.*','',' '.join(q[4]))); n+=1
                if like(x,y) and not like(im,x) and not like(im,y): bad+=1; ex=ex or (r[3],' '.join(q[4]))
            if n and bad>=max(1,n*.7): b.append((d['slug'],t,e['label'],e.get('imprint'),*ex,n))
    w('よみ_小さい字',a,['slug','題','よみ','国会']); w('版_レーベルちがい',b,['slug','題','版','頁','楽天','国会','巻']); w('範囲_画集など',g,['slug','題','作者','巻','言葉','楽天','大きさ','紹介','分類']); print(collections.Counter(r[4] for r in g).most_common(30))
if __name__=='__main__': main()
