import sqlite3,sys
sys.path.insert(0,'.cache/bulk27'); import base as B
R=B.L('rk.pkl'); N=B.L('ndl.pkl')
c=sqlite3.connect('file:.cache/db-v2.sqlite?mode=ro',uri=True); c.row_factory=sqlite3.Row
for t in sys.argv[1:]:
    for s in c.execute("select id,series_key,title,subtitle from series where title like ? limit 14",(f'%{t}%',)):
        es=list(c.execute("select * from editions where series_id=?",(s['id'],)))
        print('---',s['id'],s['series_key'][:70],'|',s['title'],'|',s['subtitle'])
        for e in es:
            v=[(x['number'],x['isbn13'],x['release_date']) for x in c.execute("select * from volumes where edition_id=? order by number",(e['id'],))]
            print('    ',e['type'],e['imprint'],len(v),' '.join(f"{a}:{b}:{str(d)[:7]}" for a,b,d in v))
nz=B.nz
for t in sys.argv[1:]:
    k=nz(t); h=[(i,r[0],r[2],r[3],r[5],r[7],r[9]) for i,r in R.items() if k in nz(r[0])]
    print('楽天の控え',t,len(h)); 
    for x in sorted(h)[:60]: print('   ',x)
    h=[(i,q[0],'/'.join(q[4]),'/'.join(q[6])[:30]) for i,q in N.items() if k in nz(q[0])]
    print('国会の控え',t,len(h)); 
    for x in sorted(h)[:60]: print('   ',x)
