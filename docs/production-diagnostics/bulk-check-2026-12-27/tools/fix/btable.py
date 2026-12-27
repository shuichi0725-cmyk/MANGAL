import sys,re,unicodedata,collections,io,json
sys.path.insert(0,'.cache/fix1227'); sys.path.insert(0,'scripts'); import pairs as P; from pairs import N,O,pg,head,W; from kyuji import T
K=json.load(io.open('data/seeds/author-keys.json',encoding='utf-8'))
def key(s):
    s=unicodedata.normalize('NFKC',re.sub('[\ufe00-\ufe0f\U000e0100-\U000e01ef]','',s)).translate(T); s=re.sub(r'株式会社|有限会社','',s); s=re.sub(r'[\s・･.,、。\-‐―_/／!！?？☆★♪♡♥○◯()（）「」『』\'’`"”“:：;；~〜＝=*＊]','',s).lower(); return re.sub('プロダクション$|プロ$','プロ',s)
print('(unknown) の頁',len(pg.get('(unknown)',[])),pg.get('(unknown)',[])[:5])
G=collections.defaultdict(list)
for n in pg:
    if n!='(unknown)': G[P.key(n) if False else key(n)].append(n)
SAME='下條よしあき 久保田眞二 光瀬龍 公野櫻子 北條知佳 坂本眞一 外薗昌也 宮﨑克 小澤さとる 尾上龍太郎 居村眞二 齋藤なずな 李學仁 柳澤一明 梅澤春人 槇村さとる 橋田壽賀子 河内遙 田渕由美子 竹宮惠子 綱渕貴仁 能條純一 芥川龍之介 藤澤勇希 西﨑義展 谷弘兒 高千穂遙 髙橋ツトム 高橋雄一郎 髙野洋 髙橋ヒロシ 髙橋龍也 會川昇 兔ろうと 安部愼一 釋英勝'.split()
CO='さいとう・プロ ダイナミックプロ フジオ・プロ 円谷プロ 安田達矢ダイナミック・プロ 日本ファルコム'.split()
rows=[];rest=[]
for k,v in G.items():
    if len(v)<2: continue
    pub=[n for n in v if n in O]; a=next((n for n in v if n in SAME),None); c=next((n for n in v if n in CO),None)
    if a or c:
        h=[head(n) for n in v]; w=W.get(a) if a else None
        rows.append(('会社の略' if c else '旧字と新字',a or '(相談)',' / '.join(f'{n}({len(set(f for f,_ in pg[n]))}頁 /author/{K.get(n)})' for n in v),' / '.join(sorted({x[0] for q in h for x in q[0]})) or '(記録なし)',' / '.join(f'{n}:'+('・'.join(f'{x[0]}{x[1]}' for x in q[1]) or '-') for n,q in zip(v,h)),(w[0] if w else '')))
    else: rest.append((v,[len(pg[n]) for n in v],len(pub)))
rows.sort(); print(len(rows),collections.Counter(r[0] for r in rows)); miss=[s for s in SAME if not any(r[1]==s for r in rows)]; print('見つからない',miss)
with io.open('docs/production-diagnostics/bulk-check-2026-12-27/same-author-candidates.tsv','w',encoding='utf-8',newline='\n') as g:
    g.write('型\tまとめる時の名前の案\t今の名前(頁数・アドレス)\t国会図書館の作者見出し\t本の作者欄の書き方(冊)\tウィキペディアの記事名\n')
    for r in rows: g.write('\t'.join(r)+'\n')
for r in rows: print('|'.join(r[:3])[:170],'| W',r[5],'| 国',r[3][:60])
print('残り(別の人か不明)',len(rest)); 
for v,c,p in sorted(rest,key=lambda x:x[2]):
    if any(n not in K for n in v) or p<2: print('  ',p,' ‖ '.join(f"{n}[{K.get(n)}|{len(set(f for f,_ in pg[n]))}] 国{head(n)[0][:2]} 本{head(n)[1][:2]} 楽{head(n)[2][:2]}" for n in v))
