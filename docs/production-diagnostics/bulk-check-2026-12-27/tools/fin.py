import io,re,pickle,random,os,shutil,collections
g=lambda n:(lambda L:(L[0],L[1:]))([l.rstrip('\n').split('\t') for l in io.open(f'out/{n}.tsv',encoding='utf-8')])
D='../../docs/production-diagnostics/bulk-check-2026-12-27'; os.makedirs(D,exist_ok=True); S={}
def put(name,src,cond=lambda r:True,c=0):
    H,R=g(src); R=[r for r in R if cond(r)]; no=[i for i,h in enumerate(H) if h in('紹介','紹介文','あらすじ')]  # 紹介文そのものは公開の置き場に入れない
    with io.open(f'{D}/{name}.tsv','w',encoding='utf-8',newline='') as f: f.write('\t'.join(h for i,h in enumerate(H) if i not in no)+'\n'+''.join('\t'.join(x for i,x in enumerate(r) if i not in no)+'\n' for r in R))
    S[name]={r[c] for r in R} if not name.startswith('b10') else {x.split('=')[0] for r in R for x in r[1:] if '=' in x}; return R
put('a1-画集','範囲_画集2',lambda r:r[5]=='題'); put('a1b-画集かも(紹介文だけ)','範囲_画集2',lambda r:r[5]!='題')
put('a2-寄せ集めの本','範囲_寄せ集め'); put('a3-漫画でない疑い','範囲_漫画でない疑い2')
put('b1-著者がまるごと違う疑い','作者_著者欄が全員ちがう',lambda r:not r[7]); put('b2-関係ない人が混ざる疑い','作者_一部がちがう'); put('b3-原作者と原案の抜け','作者_足りない人2',lambda r:r[4] in('原作者','原案')); put('b4-原作者が著者の欄に居る','作者_役ちがい')
put('b5-別の作品の情報(AniList)','AniList_別の作品2',lambda r:'作者' in r[8]); put('b6-巻の抜け','巻_頁に無い',lambda r:r[2]=='頁に無い番号'); put('b7-前の版の日付に後の版の番号','巻_発売日'); put('b7b-レーベルが違う','版_レーベルちがい'); put('b8-題の誤字の疑い','題_誤字の疑い',lambda r:not re.search('[❤♥♡]',r[1])); put('b9-題も中身も別の本','題_頁ごと違う'); put('b9b-作者の違う巻','巻_作者が違う'); put('b10-同じあらすじ','あらすじ_同じ文')
put('b7c-レーベルの持ち主が違う','版_レーベルの持ち主ちがい'); put('b11-あらすじの人名の漢字が違う','あらすじ_名前の字ちがい2'); put('b12-あらすじの姓名が紹介文に無い','あらすじ_姓名が紹介文に無い'); put('b13-文の中の作者の名前が違う','あらすじ_作者の名前ちがい')
put('b8b-題の前が落ちている','題_前が落ちている'); put('b14-対象読者がレーベルと違う','対象読者_レーベルの多数とちがう')
put('c1b-英語つきの題のよみ','よみ_題に英語が付く'); put('c1-よみが別の言葉','よみ_別の言葉'); put('c2-よみが少し違う','よみ_少しちがう',lambda r:r[7]=='False'); put('c3-よみに記号や漢字','よみ_字がまざる',lambda r:r[3] in('区切りの記号','漢字','ひらがな')); put('c4-よみが英字のまま','よみ_字がまざる',lambda r:r[3]=='かなが無い'); put('c5-作者のよみにマンガカ','作者よみ_職業つき'); put('c6-作者の名前がつながった英字','作者_英字つながり'); put('c7-作者が二重','作者_二重'); put('c8-私をワタクシと読む','よみ_私',lambda r:r[4]=='楽天はワタシ'); put('c9-小さい字が大きい字','よみ_小さい字'); put('d1-同じ題と作者の2頁','頁_同じ題と作者')
P=pickle.load(open('pages.pkl','rb')); rows=[]
for f,d in P.items():
    if (re.search('[一-鿿ァ-ヶ]は[一-鿿ァ-ヶ、]',d['title']) and 'ハ' not in d['title_kana'] and 'ワ' in d['title_kana']) or (re.search('[一-鿿ァ-ヶ]を[一-鿿ァ-ヶ、]',d['title']) and 'ヲ' not in d['title_kana']): rows.append((d['slug'],d['title'],d['title_kana']))
io.open(f'{D}/c10-助詞がワとオ.tsv','w',encoding='utf-8',newline='').write('slug\t題\tよみ\n'+''.join('\t'.join(r)+'\n' for r in rows)); S['c10-助詞がワとオ']={r[0] for r in rows}
for k,v in S.items(): print(k,len(v))
main=set().union(*[v for k,v in S.items() if k[0] in 'ab' ]); allp=set().union(*S.values()); print('a+b 候補の頁',len(main),'全部',len(allp))
pickle.dump(S,open('S.pkl','wb'))
print('b11とb12を合わせて',len(S['b11-あらすじの人名の漢字が違う']|S['b12-あらすじの姓名が紹介文に無い']),'レーベル合わせて',len(S['b7b-レーベルが違う']|S['b7c-レーベルの持ち主が違う']))
