import pickle,sys,collections
sys.path.insert(0,'.cache/bulk27'); import base as B
nz=B.nz; H=pickle.load(open('.cache/fix1228/h1.pkl','rb')); rows,sk,rest=pickle.load(open('.cache/fix1228/g9.pkl','rb'))
R={(r['stem'],r['ei']):r for r in rows}; R2={(o['stem'],o['ei']):o for o,_ in sk}
z=[]
for o in H:
    share,h,n,st,ti,im,pub,imp,first,canon,ovr=o
    r=R.get((st,0)); 
    if nz(im)==nz(imp) or (r and nz(r['now'])==nz(imp)): z.append((o,r))
print('いまのレーベル=出ていない早い版のレーベル',len(z),'うちレーベルの直しに入っている',sum(1 for _,r in z if r))
for o,r in z:
    share,h,n,st,ti,im,pub,imp,first,canon,ovr=o
    print(f"{h}/{n}",st[:40],ti[:22],'|',im,'/',pub,'→',(r['right'] if r else '-'),'| 早い版',first[1],first[2][:7],'今',first[3][0],first[3][1][:7],'canon' if canon else '','ovr' if ovr else '')
