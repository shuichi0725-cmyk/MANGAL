import json,re,glob,unicodedata,collections,sys,yaml
R=r"C:\Users\chiba shuichi\code\MANGAL"
tmap=json.load(open(R+r"\.cache\isbn-title-map.json",encoding="utf-8"))
def norm(s): return re.sub(r"[\s　・]","",unicodedata.normalize("NFKC",s or ""))
NUM=re.compile(r"^(.*?)[\s　]*[（(]?(\d{1,3})[）)]?[\s　]*$")
def bn(t):
    t=unicodedata.normalize("NFKC",t or "").strip(); m=NUM.match(t)
    return (norm(m.group(1)),int(m.group(2))) if m and m.group(1).strip() else (None,None)
twins=collections.defaultdict(set)
for i,t in tmap.items():
    b,n=bn(t)
    if b: twins[(b,n)].add(i)
eo=json.load(open(R+r"\data\seeds\edition-overrides.json",encoding="utf-8"))
tabs=[]
for k,v in eo.items():
    for e in v.get("editions") or []:
        tabs.append(("override",k,e.get("label"),[(x.get("number"),str(x.get("isbn13"))) for x in e.get("volumes") or [] if x.get("isbn13")]))
for f in glob.glob(R+r"\data\seeds\edition-canonical\*.yml"):
    d=yaml.safe_load(open(f,encoding="utf-8")) or {}
    L=[(d.get("canonical_label") or "通常版",d.get("volumes") or [])]+[(x.get("label"),x.get("volumes") or []) for x in d.get("extra_editions") or []]
    if d.get("compact_edition"): L.append((d["compact_edition"].get("label"),d["compact_edition"].get("volumes") or []))
    for lb,vs in L: tabs.append(("canonical",d.get("slug"),lb,[(x.get("number"),str(x.get("isbn13"))) for x in vs if x.get("isbn13")]))
need=set()
for _,_,_,vs in tabs:
    for n,i in vs:
        need.add(i); b,_=bn(tmap.get(i))
        if b: need|=twins[(b,n)]
ser={}; pubc={}
with open(R+r"\.cache\rakuten-isbn-delta.jsonl",encoding="utf-8") as f:
    for ln in f:
        k=ln[10:23]
        if k in need:
            try:o=json.loads(ln)
            except: continue
            it=o.get("item") or {}
            ser[k]=norm(it.get("seriesName")); 
def key(s):  # 表記ゆれを丸める(英字/記号/コミックス語を落とす)
    s=re.sub(r"[A-Za-z0-9〔〕\[\]()（）/／\-]","",s or "")
    return s.replace("コミックス","").replace("コミック","")
rows=[]
for kind,slug,lb,vs in tabs:
    ks=collections.Counter(key(ser.get(i,"")) for _,i in vs if ser.get(i))
    if len(ks)<2: continue
    major=ks.most_common(1)[0][0]
    bad=[]
    for n,i in vs:
        if key(ser.get(i,""))==major or not ser.get(i): continue
        b,tn=bn(tmap.get(i))
        if not b: continue
        alt=[j for j in twins[(b,n)] if j!=i and key(ser.get(j,""))==major]
        if alt: bad.append(f"{n}:{i}({ser.get(i)})→{alt[0]}")
    if bad: rows.append((kind,slug,lb,len(vs),len(bad)," ".join(bad[:6])))
for r in sorted(rows,key=lambda r:-r[4]): print("\t".join(map(str,r)))
print(len(rows),file=sys.stderr)
