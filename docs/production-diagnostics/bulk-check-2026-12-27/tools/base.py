import sys,pickle,re,unicodedata,time,random,collections,json,os
sys.stdout.reconfigure(encoding='utf-8')
O=os.path.dirname(os.path.abspath(__file__)); L=lambda n:pickle.load(open(os.path.join(O,n),'rb'))
OLD=str.maketrans('澤邊邉齋齊斎髙﨑嶋嶌廣濱櫻龍瀧眞國學會惠榮實圓藝壽將彌淺澁黑德增冨峯嵜舘桒槇凛渕','沢辺辺斉斉斉高崎島島広浜桜竜滝真国学会恵栄実円芸寿将弥浅渋黒徳増富峰崎館桑槙凜淵')
K2H={i:i-0x60 for i in range(0x30a1,0x30f7)}
def nz(s):
    s=unicodedata.normalize('NFKC',str(s or '')).lower().translate(OLD).translate(K2H)
    return re.sub(r"[\s\u3000・･\-ー‐－―—~〜～!！?？,，.．。、'’\"“”‘「」『』【】\[\]()（）<>＜＞《》〈〉:：;；/／&＆+＋=＝*＊★☆♥♡♪#＃@＠|｜_…‥´`^\\]",'',s)
NUM=r'(?:第?\s*[0-9]+\s*(?:巻|集|部|話)?|[上中下前後]巻?|[ivx]+|[①-⑳])'
def base(t):
    """楽天の題から巻の数字を落とす"""
    t=unicodedata.normalize('NFKC',t or '')
    for _ in range(3): t=re.sub(r'\s*[\(（\[【]?\s*(?:第|巻|vol\.?|volume)?\s*\d+\s*(?:巻|集)?\s*[\)）\]】]?\s*$','',t,flags=re.I) or t
    return t
def man(s):
    s=unicodedata.normalize('NFKC',s or '').replace(',','').replace('，','')
    return nz(re.sub(r'(漫画家|マンガ家|作家|19\d\d-.*$|\d{4}-)','',s))
def ndlnames(n):
    out=set()
    for x,_ in n[5]:
        p=[q.strip() for q in x.split(',')]; p=[q for q in p if q and not re.match(r'^(漫画家|マンガ家|作家|\d{4}.*|イラストレーター|小説家|脚本家|原作者)',q)]
        out.add(man(''.join(p[:2])))
    for x in n[6]:
        y=re.sub(r'[\[\]\(\)（）]',' ',x); y=re.sub(r'\s*(原作|作画|漫画|まんが|マンガ|著|作|画|絵|脚本|構成|編|監修|原案|キャラクター原案|キャラクターデザイン|文|訳|協力|企画|シナリオ|ストーリー|共著|ほか|他|イラスト|編集|原著|コミカライズ|漫|劇画)+\s*$','',y.strip())
        for z in re.split(r'[,，/／;；]|\s・\s',y):
            if z.strip(): out.add(man(z))
    return {o for o in out if o}
def rknames(r): return {man(x) for x in re.split(r'[/／,、]',r[5]) if man(x)}
def vols(d):
    for ei,e in enumerate(d.get('editions') or []):
        for v in e.get('volumes') or []: yield ei,e,v
