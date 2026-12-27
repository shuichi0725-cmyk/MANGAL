import json,io,re,pickle,collections,unicodedata,sys
sys.path.insert(0,'scripts'); import _wiki_local as W
N=pickle.load(open('.cache/fix1227/now.pkl','rb')); K=json.load(io.open('.cache/fix1227/akeys-fin.json',encoding='utf-8')); O=json.load(io.open('.cache/fix1227/akeys-old.json',encoding='utf-8')); R=json.load(io.open('data/seeds/author-keys.json',encoding='utf-8'))
nd=pickle.load(open('.cache/bulk27/ndl.pkl','rb')); rk=pickle.load(open('.cache/bulk27/rk.pkl','rb'))
T=str.maketrans('髙﨑德濵濱邉邊齋齊斉澤廣櫻眞惠龍瀧國學圓與壽榮藏黑冨嶋嶌舘桒薗藪渕淵澁彌禮燈驒凜廐祐鷗鴎槇曾淺專團圖實寶對峯﨟頼德彥將絵畫眞來麥黃靜齡瑤遥條槙莊諸兒亞惡變櫂遙條竜','高崎徳浜浜辺辺斎斎斎沢広桜真恵竜滝国学円与寿栄蔵黒富島島館桑園薮淵淵渋弥礼灯騨凛厩祐鴎鴎槙曽浅専団図実宝対峰臈頼徳彦将絵画真来麦黄静齢瑶遥条槙荘諸児亜悪変櫂遥条竜')
def key(s):
    s=unicodedata.normalize('NFKC',s).translate(T); return re.sub(r'[\s・･.,、。\-‐―_/／!！?？☆★♪♡♥()（）「」『』\'’`"”“:：;；~〜＝=*＊]','',s).lower()
pg=collections.defaultdict(list)
for f,p in N.items():
    for k in('authors','original_authors'):
        for a in p.get(k) or []: pg[a['name']].append((f,k[0]))
G=collections.defaultdict(list)
for n in K: G[key(n)].append(n)
def head(n):
    c=collections.Counter(); raw=collections.Counter(); rr=collections.Counter()
    for f,_ in pg[n]:
        for e in N[f]['editions']:
            for v in e['volumes']:
                i=v.get('isbn13'); d=nd.get(i); r=rk.get(i)
                if d:
                    for h in d[5]:
                        if key(h[0])==key(n) or key(h[0]).startswith(key(n)): c[h[0]]+=1
                    for t in d[6] or []:
                        for w in re.split(r'[,、]|\s(?:著|作|画|漫画|原作|作画|編|監修)',t):
                            if key(w)==key(n): raw[w.strip()]+=1
                if r:
                    for w in re.split('/',r[5] or ''):
                        if key(w)==key(n): rr[w.strip()]+=1
    return c.most_common(3),raw.most_common(3),rr.most_common(3)
if __name__=='__main__':
    i=0
    for k,v in sorted(G.items(),key=lambda x:x[1][0]):
        if len(v)<2 or not k: continue
        i+=1; print(f'【{i}】')
        for n in v:
            w=W.get(n); wt=(w[0],bool(re.search('漫画家|マンガ家|小説家|作家|会社|プロダクション|脚本|原作',w[1][:1500]))) if w else None; h=head(n)
            print('  ',n,R[n],'公開' if n in O else '新',f'{len(pg[n])}頁','国',h[0],'本',h[1],'楽',h[2],'W',wt)
