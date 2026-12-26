from chk import *
import difflib
def main():
    from janome.tokenizer import Tokenizer
    tk=Tokenizer(); per=lambda x:(lambda K:any('人名' in k.part_of_speech for k in K) and not any(k.part_of_speech.startswith(('動詞','副詞','助')) for k in K))(list(tk.tokenize(x)))
    A=alias(); a=[]; b=[]; c=[]
    # 1) あらすじの中の「○○による」「○○の短編集」が、作者の名前と違う
    RX=re.compile(r'([一-鿿々ァ-ヶー・]{2,10})(?:氏|さん)?(?:による|が描く|の描く|の手による|の(?:初|デビュー|傑作|人気|最新|代表)?(?:短編集|短篇集|作品集|読み切り集|読切集|デビュー作|単行本|代表作)|が贈る|の贈る)')
    BAD=re.compile('作者|著者|作家|漫画|女性|男性|少女|少年|監督|本人|原作|自身|編集|複数|新人|豪華|鬼才|巨匠|名手|気鋭|実力|人気|注目|異色|同人|読切|学園|恋愛|珠玉|待望|同名|初期|完全|最新|短編|表題|作品|青春|日常|複数|脚本|小説|著名')
    # 2) レーベルの持ち主の出版社と、頁の版の出版社が違う
    own=collections.defaultdict(collections.Counter)
    for f,d in P.items():
        for e in d['editions']:
            if e.get('imprint') and e.get('publisher'): own[nz(e['imprint'])][e['publisher']]+=1
    pn=lambda s:re.sub('(株式会社|出版社|書店|書房|出版|新社|社)','',nz(s))
    for f,d in P.items():
        S=((d.get('synopsis') or '')+' '+(d.get('catch') or '')).strip(); V=list(vols(d)); au=[x['name'] for x in (d.get('authors') or [])+(d.get('original_authors') or [])]
        if S:
            T=nz(' '.join((RK.get(str(v.get('isbn13') or '')) or ['']*12)[11]+' '+(RK.get(str(v.get('isbn13') or '')) or ['']*12)[5]+' '+' '.join((ND.get(str(v.get('isbn13') or '')) or ['']*11)[6] or []) for _,e,v in V)+d['title']+' '.join(au)); al=set()
            for x in au: al|=A.get(man(x),set())
            for x in RX.findall(S):
                y=nz(x)
                if len(y)<2 or y in T or BAD.search(x) or any(y in z or z in y for z in al): continue
                if not per(x): continue
                a.append((d['slug'],d['title'],x,'・'.join(au),S[:120])); break
        for e in d['editions']:
            k=nz(e.get('imprint') or ''); p=e.get('publisher') or ''
            if not k or not p: continue
            C=own[k]; n=sum(C.values()); q,m=C.most_common(1)[0]
            if n>=12 and m>=n*.85 and pn(q)!=pn(p) and not(pn(q) in pn(p) or pn(p) in pn(q)):
                r=next((RK[str(v['isbn13'])] for v in e['volumes'] if str(v.get('isbn13')) in RK),None); w2=next((ND[str(v['isbn13'])] for v in e['volumes'] if str(v.get('isbn13')) in ND),None)
                L_=[z for z in ((r or ['']*8)[3],' '.join(w2[4]) if w2 else '') if z]
                if any(like(k,nz(re.sub(';.*','',z))) for z in L_) or '角川' in p+q and 'KADOKAWA' in p+q+(r or ['']*8)[7]: continue
                b.append((d['slug'],d['title'],e['label'],e['imprint'],p,q,f'{m}/{n}',(r or ['']*8)[7],(r or ['']*8)[3],' '.join(w2[4]) if w2 else '',len(e['volumes'])))
        # 3) 楽天の題に英語などが付いていて、よみがまるで違う
        r=next((RK[str(v['isbn13'])] for _,e,v in V if str(v.get('isbn13')) in RK),None); q=next((ND[str(v['isbn13'])] for _,e,v in V if str(v.get('isbn13')) in ND),None)
        if r and not q:
            t=nz(base(r[0])); T0=nz(d['title']); K=kn(d['title_kana']); y=re.sub(r'(ダイ|VOL)?[0-9]+(カン)?$','',kn(r[1]))
            if t!=T0 and t.startswith(T0) and len(T0)>=2 and K and y and not y.startswith(K[:max(2,len(K)//2)]) and K not in y and difflib.SequenceMatcher(None,K,y).ratio()<.5: c.append((d['slug'],d['title'],d['title_kana'],r[0],r[1]))
    w('あらすじ_作者の名前ちがい',a,['slug','題','あらすじの名前','頁の作者','あらすじ']); w('版_レーベルの持ち主ちがい',b,['slug','題','版','レーベル','頁の社','レーベルの社','割合','楽天の社','楽天のレーベル','国会のレーベル','巻']); w('よみ_題に英語が付く',c,['slug','題','よみ','楽天の題','楽天のよみ'])
if __name__=='__main__': main()
