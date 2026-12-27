import os,yaml,pickle,sys
from concurrent.futures import ProcessPoolExecutor
os.chdir('.')
def ld(f): return f,yaml.load(open('data/manga.v2/'+f,encoding='utf-8'),Loader=yaml.CSafeLoader)
if __name__=='__main__':
    fs=[f for f in os.listdir('data/manga.v2') if f.endswith('.yml')]
    with ProcessPoolExecutor(12) as ex: N=dict(ex.map(ld,fs,chunksize=300))
    pickle.dump(N,open('.cache/fix1227/now.pkl','wb')); print(len(N))
