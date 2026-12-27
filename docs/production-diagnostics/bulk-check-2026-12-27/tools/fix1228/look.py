import sys; sys.path.insert(0,'.cache/bulk27'); import base as B
P=B.L('pages.pkl'); R=B.L('rk.pkl'); N=B.L('ndl.pkl'); M=B.L('madb.pkl')
for s in sys.argv[1:]:
    d=P[s+'.yml']; print('=====',s,d['title'],'・'.join(a['name'] for a in d['authors']),d.get('publisher'))
    for e in d['editions']:
        print('  [',e['type'],e.get('label'),'|',e.get('imprint'),'|',e.get('publisher'),len(e['volumes']))
        for v in e['volumes'][:int(__import__('os').environ.get('NV','8'))]:
            i=str(v.get('isbn13') or ''); r=R.get(i); q=N.get(i); m=M.get(i)
            print('    ',v.get('number'),i,v.get('release_date'),'楽',(r[0],r[3],r[9],r[7]) if r else '-','国',(q[0],'/'.join(q[4]),'/'.join(q[6])[:30]) if q else '-','種',(m[0][7],) if m else '-')
