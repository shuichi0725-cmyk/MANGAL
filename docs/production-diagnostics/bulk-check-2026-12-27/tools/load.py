# 総点検の下ごしらえ: 手元の資料を ISBN で引ける形に縮める(読むだけ・本番のデータは触らない)
import sys,json,gzip,pickle,os,re,io,time,sqlite3,glob
sys.stdout.reconfigure(encoding='utf-8')
R=r'C:\Users\chiba shuichi\code\MANGAL'; C=R+r'\.cache'; O=C+r'\bulk27'
t0=time.time()
def save(n,o): pickle.dump(o,open(O+'\\'+n,'wb'),protocol=5); print(n,len(o),f'{time.time()-t0:.0f}s')
def rakuten():
    K=('title','titleKana','subTitle','seriesName','contents','author','authorKana','publisherName','size','salesDate','booksGenreId','itemCaption'); d={}; miss=0
    for p in (C+r'\rakuten-isbn.jsonl',C+r'\rakuten-isbn-delta.jsonl'):
        with open(p,'rb') as f:
            for l in f:
                try: o=json.loads(l)
                except Exception: continue
                it=o.get('item')
                if not it: miss+=1; continue
                x=[it.get(k) or '' for k in K]; x[11]=x[11][:500]; d[o.get('isbn') or it.get('isbn')]=tuple(x)
    print('楽天に無い',miss); save('rk.pkl',d)
def ndl():
    d={}
    with gzip.open(C+r'\ndl-dump\all.jsonl.gz','rt',encoding='utf-8') as f:
        for l in f:
            o=json.loads(l); v=lambda k:[x.get('value','') for x in o.get(k) or []]
            t=(o['title'][0]['value'] if o['title'] else '',o['title'][0].get('kana','') if o['title'] else '',v('volume'),v('volume_title'),v('series'),
               [(x.get('name',''),x.get('kana','')) for x in o.get('creators') or []],o.get('dc_creator') or [],o.get('publisher') or [],o.get('date') or o.get('issued') or '',o.get('edition') or '',o.get('class') or [],o.get('audience') or [],o.get('extent') or '',o.get('genre') or [],v('alternative'),o.get('why'))
            for i in o.get('isbn') or []:
                i=re.sub(r'\D','',i)
                if len(i)==13 and (i not in d or len(t[6])>len(d[i][6])): d[i]=t
    save('ndl.pkl',d)
def madb():
    c=sqlite3.connect('file:'+C.replace('\\','/')+'/db-v2.sqlite?mode=ro',uri=True); d={}
    ed={r[0]:r[1:] for r in c.execute('select id,series_id,type,label,imprint from editions')}
    cols=[r[1] for r in c.execute('pragma table_info(series)')]; print(cols)
    se={r[0]:r[1:] for r in c.execute('select id,series_key,title,title_kana,qid,publisher_key from series')}
    for i,e,n,lab,dt in c.execute('select isbn13,edition_id,number,volume_label,release_date from volumes where isbn13 is not null'):
        s,ty,la,im=ed[e]; d.setdefault(i,[]).append((s,*se[s],ty,im,n,lab,dt))
    save('madb.pkl',d)
    raw=json.load(open(C+r'\madb-isbn-creators-raw.json',encoding='utf-8')); print('raw',type(raw),len(raw),list(raw.items())[:3] if isinstance(raw,dict) else raw[:3])
def one(f):
    import yaml
    return f,yaml.load(io.open(R+'\\data\\manga.v2\\'+f,encoding='utf-8'),Loader=getattr(yaml,'CSafeLoader',yaml.SafeLoader))
def pages():
    from multiprocessing import Pool
    D=R+r'\data\manga.v2'; st={e.name:e.stat() for e in os.scandir(D) if e.name.endswith('.yml')}; b={}
    lim=os.path.getmtime(C+r'\manga-bundle.ndjson')
    with io.open(C+r'\manga-bundle.ndjson',encoding='utf-8') as f:
        for l in f:
            o=json.loads(l); s=st.get(o['f'])
            if s and s.st_size==o['s'] and s.st_mtime<lim: b[o['f']]=o['d']
    todo=[f for f in st if f not in b]; print('頁',len(st),'控えから',len(b),'読み直し',len(todo),f'{time.time()-t0:.0f}s')
    with Pool(8) as p:
        for f,d in p.imap_unordered(one,todo,chunksize=20): b[f]=d
    save('pages.pkl',b)
if __name__=='__main__': globals()[sys.argv[1]]()
