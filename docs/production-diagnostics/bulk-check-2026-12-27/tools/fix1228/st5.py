import re,pickle,json,shutil,os,runpy,io,contextlib
buf=io.TextIOWrapper(io.BytesIO(),encoding='utf-8')
with contextlib.redirect_stdout(buf): g=runpy.run_path('.cache/fix1228/pubdiff2.py')
b=[x for x in g['blank'] if x[5]>=.95]; print('社名の空き',len(g['blank']),'うち番号だけで言い切れる',len(b))
rows,sk,rest=pickle.load(open('.cache/fix1228/g9.pkl','rb'))
hand='uchuu-kazoku-carlvinson tetsuwan-birdy ookami-jingisukan jientoruman gomiyashiki-to-toipuudoru-to-watashi uchuusenkanyamato genji-monogatari-2023 genji-monogatari-masaki-1983 waga-seishun-no-arcadia kozame-kaikyou kamuidendainibu shina-dark greed-packet-unlimited onii-sama-e shigatsukaidan iraka-no-nami cross-2002 pokkii-kun tenshitachi-no-machi onii-chan-control'.split()
L=sorted({r['stem'] for r in rows}|{x[0] for x in b}|set(hand)); 
for s in L: assert os.path.exists(f'data/manga.v2/{s}.yml'),s
os.makedirs('.cache/fix1228/before5',exist_ok=True)
for s in L: shutil.copy2(f'data/manga.v2/{s}.yml',f'.cache/fix1228/before5/{s}.yml')
k=(len(L)+2)//3
for j in range(3): open(f'.cache/fix1228/stems5_{j}.txt','w',encoding='utf-8',newline='\n').write('\n'.join(L[j*k:(j+1)*k])+'\n')
pickle.dump((L,b,hand),open('.cache/fix1228/st5.pkl','wb')); print('作り直す頁',len(L),k)
with open('data/seeds/edition-fix-changelog.jsonl','a',encoding='utf-8',newline='\n') as w:
    for r in rows: w.write(json.dumps({'op':'edition-label','slug':r['slug'],'tab':r['label'],'isbn13':r['isbn'][0],'before':r['now'],'after':r['right'] or None,'why':r['why'],'seed':'edition-label-fix.tsv','go':'ユーザ Go「直して、残作業12もやって」(2026-12-28)','at':'2026-12-28','backup':'.cache/fix1228/before5','reversible':True},ensure_ascii=False)+'\n')
