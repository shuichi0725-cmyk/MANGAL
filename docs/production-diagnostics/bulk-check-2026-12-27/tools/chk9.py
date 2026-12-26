import sys
from chk import *
from multiprocessing import Pool
KJ='一-鿿々'
NAMEAFTER='はがをとにのもやへ、。」）)'
def runs(s): return set(re.findall(f'[{KJ}]{{2,5}}',s))
def job(chunk):
    from janome.tokenizer import Tokenizer
    t=Tokenizer(); out=[]; word={}
    def isword(x):
        if x not in word:
            k=list(t.tokenize(x)); word[x]=(len(k)==1 and '人名' not in k[0].part_of_speech and not k[0].part_of_speech.startswith('名詞,固有')) or (len(k)>1 and all('人名' not in z.part_of_speech and z.part_of_speech.startswith(('名詞,一般','名詞,サ変','接頭','名詞,接尾','名詞,形容','名詞,副詞','名詞,数','動詞','形容')) and len(z.surface)>1 for z in k))
        return word[x]
    for slug,title,S,T,au in chunk:
        near=[]; A=nz(''.join(au))
        RT=[y for y in runs(T) if y not in S]
        for x in runs(S):
            if x in T or x in title or nz(x) in A: continue
            c=[y for y in RT if len(y)==len(x) and sum(a==b for a,b in zip(x,y))>=max(1,len(x)-1) ]
            if not c or isword(x): continue
            c=[y for y in c if not isword(y)]
            if c: near.append((x,c[0]))
        if near: out.append(('近い',slug,title,' ・ '.join(f'{x}→{y}' for x,y in near[:4]),len(near),S[:110],T[:170]))
        # 名前らしい語 = 姓+名(人名,姓 + 人名,名 か 漢字)で、紹介文に1つも出てこない
        full=[]; k=list(t.tokenize(S)); i=0
        while i<len(k):
            if '人名,姓' in k[i].part_of_speech and i+1<len(k) and (('人名,名' in k[i+1].part_of_speech) or ('人名' in k[i+1].part_of_speech)): full.append((k[i].surface,k[i+1].surface)); i+=2
            else: i+=1
        full=[(a,b) for a,b in dict.fromkeys(full) if nz(a+b) not in A]
        if full and len(T)>=60:
            hit=[(a,b) for a,b in full if a in T or b in T]
            if not hit: out.append(('姓名が無い',slug,title,'・'.join(a+b for a,b in full[:5]),len(full),S[:110],T[:170]))
    return out
def main():
    J=[]
    for f,d in P.items():
        S=((d.get('synopsis') or '')+' '+(d.get('catch') or '')).strip()
        if not S: continue
        T=' '.join((RK.get(str(v.get('isbn13') or '')) or ['']*12)[11] for _,e,v in vols(d)); T=re.sub(r'\s+',' ',T).strip()
        if len(T)<20: continue
        J.append((d['slug'],d['title'],S,T,[a['name'] for a in (d.get('authors') or [])+(d.get('original_authors') or [])]))
    print('比べた頁',len(J)); C=[J[i::48] for i in range(48)]
    with Pool(7) as p: R=[r for x in p.imap_unordered(job,C) for r in x]
    w('あらすじ_名前の字ちがい',[r[1:] for r in R if r[0]=='近い'],['slug','題','あらすじ→紹介文','数','あらすじ','紹介文']); w('あらすじ_姓名が紹介文に無い',[r[1:] for r in R if r[0]=='姓名が無い'],['slug','題','姓名','数','あらすじ','紹介文'])
if __name__=='__main__': main()
