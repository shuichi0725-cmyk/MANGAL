import os,shutil,time
from concurrent.futures import ThreadPoolExecutor
os.chdir('.'); t=time.time(); D='.cache/fix1227/newdata'; Q='.cache/proddata'
os.makedirs(D+'/manga',exist_ok=True); src={f for f in os.listdir('data/manga.v2') if f.endswith('.yml')}
for f in set(os.listdir(D+'/manga'))-src: os.remove(D+'/manga/'+f)
def cp(f):
    a='data/manga.v2/'+f; b=D+'/manga/'+f
    s=os.stat(a)
    if os.path.exists(b) and os.stat(b).st_size==s.st_size and abs(os.stat(b).st_mtime-s.st_mtime)<1: return 0
    shutil.copy2(a,b); return 1
with ThreadPoolExecutor(16) as ex: n=sum(ex.map(cp,src,chunksize=200))
for r,ds,fs in os.walk(Q):
    rel=os.path.relpath(r,Q).replace('\\','/')
    if rel=='manga' or rel.startswith('manga/'): ds[:]=[]; continue
    for f in fs:
        p=(rel+'/' if rel!='.' else '')+f; s='data/'+p if os.path.exists('data/'+p) else Q+'/'+p; o=D+'/'+p; os.makedirs(os.path.dirname(o),exist_ok=True); shutil.copy2(s,o)
print(n,len(src),round(time.time()-t),'秒')
