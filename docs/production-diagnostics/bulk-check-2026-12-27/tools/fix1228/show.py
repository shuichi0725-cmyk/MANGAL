import yaml,sys,pickle
L=getattr(yaml,'CSafeLoader',yaml.SafeLoader)
for s in open(sys.argv[1]).read().split():
    d=yaml.load(open(f'data/manga.v2/{s}.yml',encoding='utf-8'),Loader=L); b=yaml.load(open(f'.cache/fix1228/before5/{s}.yml',encoding='utf-8'),Loader=L)
    f=lambda d:(d['year_started'],d['year_ended'],d['status'],d['publisher'],d.get('publishers'),d.get('subtitle'),[a['name']+':'+a['role'] for a in d['authors']],[a['name'] for a in d.get('original_authors') or []],d.get('magazine'),d.get('demographic'),d['genres'],d.get('anilist_id'))
    print('==',s,d['title']); x,y=f(b),f(d)
    for n,p,q in zip('始 終 状態 社 社たち 副題 作者 原作 雑誌 読者 ジャンル AniList'.split(),x,y):
        if p!=q: print('    ',n,p,'→',q)
    for e in d['editions']: print('   [',e['type'],e['label'],'|',e.get('publisher'),'/',e.get('imprint'),'] ',len(e['volumes']),' '.join(f"{v['number']}:{(v.get('isbn13') or '-')[-7:]}:{v.get('release_date')}{'絵' if v.get('cover_url') else ''}" for v in e['volumes'][:4]),'…' if len(e['volumes'])>4 else '')
