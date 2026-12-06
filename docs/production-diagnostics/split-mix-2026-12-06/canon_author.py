import json,gzip,glob,re,unicodedata,yaml,os,sys,collections
R=r"C:\Users\chiba shuichi\code\MANGAL"
def nm(s):
    s=unicodedata.normalize("NFKC",s or "")
    s=re.sub(r"[（(][^）)]*[）)]","",s)
    s=re.sub(r"\[.*?\]|著|画|作画|原作|漫画|作|脚本|監修|構成|ほか|編|訳|[\s　・.,、&＆/／]","",s)
    return s
tabs=[]
for p in glob.glob(R+r"\data\seeds\edition-canonical\*.yml"):
    d=yaml.safe_load(open(p,encoding="utf-8")) or {}
    if not d.get("slug"): continue
    L=[(d.get("canonical_label") or "通常版",d.get("volumes") or [])]+[(x.get("label"),x.get("volumes") or []) for x in d.get("extra_editions") or []]
    if d.get("compact_edition"): L.append((d["compact_edition"].get("label"),d["compact_edition"].get("volumes") or []))
    for lb,vs in L:
        tabs.append((d["slug"],lb,[str(v.get("isbn13")) for v in vs if v.get("isbn13")]))
need={i for _,_,vs in tabs for i in vs}
au={}
with open(R+r"\.cache\rakuten-isbn-delta.jsonl",encoding="utf-8") as f:
    for ln in f:
        k=ln[10:23]
        if k in need:
            it=json.loads(ln).get("item") or {}; au.setdefault(k,set()).update(nm(x) for x in re.split(r"[/／]",it.get("author") or "") if nm(x))
with gzip.open(R+r"\.cache\ndl-dump\all.jsonl.gz","rt",encoding="utf-8") as f:
    for ln in f:
        m=re.search(r'"isbn": \[([^\]]*)\]',ln)
        if not m: continue
        ks=re.findall(r'"(\d{13})"',m.group(1))
        ks=[k for k in ks if k in need]
        if not ks: continue
        o=json.loads(ln)
        names=set()
        for c in o.get("dc_creator") or []:
            for x in re.split(r"[,、]",c): 
                if nm(x): names.add(nm(x))
        for k in ks: au.setdefault(k,set()).update(names)
rows=[]
pagecache={}
for slug,lb,vs in tabs:
    if not vs: continue
    if slug not in pagecache:
        p=R+f"\data\manga.v2\{slug}.yml"
        pagecache[slug]=yaml.safe_load(open(p,encoding="utf-8")) if os.path.exists(p) else None
    d=pagecache[slug]
    if not d: continue
    pa={nm(a.get("name")) for k in ("authors","original_authors") for a in (d.get(k) or [])}
    pa={x for x in pa if x}
    known=[i for i in vs if au.get(i)]
    if not known or not pa: continue
    def ok(i): return any(x in y or y in x for x in au[i] for y in pa)
    bad=[i for i in known if not ok(i)]
    if len(bad)==len(known):
        ex=sorted(au[bad[0]])[:4]
        rows.append((slug,d.get("title"),lb,len(vs),len(bad),"・".join(sorted(pa))[:30],"・".join(ex)[:40],bad[0]))
out=sys.argv[1]
with open(out,"w",encoding="utf-8") as f:
    f.write("slug\ttitle\ttab\tvols\tforeign\tpage_authors\ttab_authors(例)\tisbn例\n")
    for r in sorted(rows): f.write("\t".join(map(str,r))+"\n")
print("canonicalタブ",len(tabs),"著者が頁と全く重ならないタブ",len(rows),"頁",len({r[0] for r in rows}))
