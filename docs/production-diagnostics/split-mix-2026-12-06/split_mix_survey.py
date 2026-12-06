# カムイ外伝型の横展開調査(読み取り専用)
#  A: 頁の全ISBNが別の1頁に含まれる(全集だけの頁型)
#  B: 1つの通し番号の版が複数頁に割れている(第1部/第2部型) = 楽天題「基題（N）」で判定
#  C: override/canonical の1タブに楽天seriesNameが2種以上混ざる(叢書×ビッグコミックス型)
import json, re, glob, os, sys, unicodedata, collections
R = r"C:\Users\chiba shuichi\code\MANGAL"
OUT = sys.argv[1]
idx = json.load(open(R + r"\.cache\isbn-page-index.json", encoding="utf-8"))
tmap = json.load(open(R + r"\.cache\isbn-title-map.json", encoding="utf-8"))
page = collections.defaultdict(set)
for i, ps in idx.items():
    for p in ps:
        page[p].add(i)

def norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    return re.sub(r"[\s　・]", "", s)

NUM = re.compile(r"^(.*?)[\s　]*[（(]?(\d{1,3})[）)]?[\s　]*$")
def base_num(t):
    t = unicodedata.normalize("NFKC", t or "").strip()
    m = NUM.match(t)
    if not m or not m.group(1).strip():
        return None, None
    return norm(m.group(1)), int(m.group(2))

# ---- A
rowsA = []
for p, s in page.items():
    if len(s) < 2:
        continue
    cand = collections.Counter()
    for i in s:
        for q in idx[i]:
            if q != p:
                cand[q] += 1
    for q, n in cand.items():
        if n == len(s):
            t = tmap.get(sorted(s)[0], "")
            rowsA.append((p, q, len(s), len(page[q]), t))
# ---- B
pb = collections.defaultdict(lambda: collections.defaultdict(set))  # base -> page -> nums
for p, s in page.items():
    for i in s:
        b, n = base_num(tmap.get(i))
        if b and len(b) >= 2:
            pb[b][p].add((n, i[:9]))   # 出版社記号(978-4-XX-…)の帯と組で
rowsB = []
for b, pp in pb.items():
    if len(pp) < 2:
        continue
    # 同じ出版社帯で、番号が重ならず、合わせると1から連続する頁の組
    bypre = collections.defaultdict(dict)
    for p, ns in pp.items():
        for n, pre in ns:
            bypre[pre].setdefault(p, set()).add(n)
    for pre, m in bypre.items():
        if len(m) < 2:
            continue
        allnums = [n for ns in m.values() for n in ns]
        if len(allnums) != len(set(allnums)):
            continue
        u = sorted(allnums)
        if u[0] == 1 and u == list(range(1, len(u) + 1)) and all(min(ns) > 1 for p, ns in m.items() if p != min(m, key=lambda x: min(m[x]))):
            rowsB.append((b, pre, " | ".join(f"{p}:{min(ns)}-{max(ns)}" for p, ns in sorted(m.items(), key=lambda x: min(x[1])))))
# ---- C
eo = json.load(open(R + r"\data\seeds\edition-overrides.json", encoding="utf-8"))
tabs = []
for k, v in eo.items():
    for e in v.get("editions") or []:
        for vs in [e.get("volumes") or []] + [x.get("volumes") or [] for x in (e.get("versions") or [])]:
            tabs.append(("override", k, e.get("label"), [(x.get("number"), str(x.get("isbn13"))) for x in vs if x.get("isbn13")]))
for f in glob.glob(R + r"\data\seeds\edition-canonical\*.yml"):
    import yaml
    d = yaml.safe_load(open(f, encoding="utf-8")) or {}
    lists = [(d.get("canonical_label") or "通常版", d.get("volumes") or [])]
    if d.get("compact_edition"):
        lists.append((d["compact_edition"].get("label"), d["compact_edition"].get("volumes") or []))
    for xe in d.get("extra_editions") or []:
        lists.append((xe.get("label"), xe.get("volumes") or []))
    for lb, vs in lists:
        tabs.append(("canonical", d.get("slug"), lb, [(x.get("number"), str(x.get("isbn13"))) for x in vs if x.get("isbn13")]))
need = {i for _, _, _, vs in tabs for _, i in vs}
series = {}
with open(R + r"\.cache\rakuten-isbn-delta.jsonl", encoding="utf-8") as f:
    for ln in f:
        k = ln[10:23]
        if k not in need:
            continue
        try:
            o = json.loads(ln)
        except Exception:
            continue
        series[o["isbn"]] = norm((o.get("item") or {}).get("seriesName"))
rowsC = []
for kind, slug, lb, vs in tabs:
    ss = collections.Counter(series[i] for _, i in vs if series.get(i))
    if len(ss) >= 2:
        minor = min(ss.values())
        detail = " / ".join(f"{s}×{n}" for s, n in ss.most_common())
        # 題の番号とタブの番号の食い違い
        mism = sum(1 for n, i in vs if base_num(tmap.get(i))[1] not in (None, n))
        rowsC.append((kind, slug, lb, len(vs), minor, mism, detail))
os.makedirs(OUT, exist_ok=True)
with open(OUT + "/A_subset_pages.tsv", "w", encoding="utf-8") as f:
    f.write("page\tcontained_in\tpage_isbns\tother_isbns\tsample_title\n")
    for r in sorted(rowsA): f.write("\t".join(map(str, r)) + "\n")
with open(OUT + "/B_run_split.tsv", "w", encoding="utf-8") as f:
    f.write("base_title\tisbn_prefix\tpages(min-max)\n")
    for r in sorted(rowsB): f.write("\t".join(map(str, r)) + "\n")
with open(OUT + "/C_mixed_tab.tsv", "w", encoding="utf-8") as f:
    f.write("seed\tslug\ttab\tvols\tminor_count\tnum_mismatch\tseries_mix\n")
    for r in sorted(rowsC, key=lambda r: (-r[4], r[1])): f.write("\t".join(map(str, r)) + "\n")
print("A", len(rowsA), "B", len(rowsB), "C", len(rowsC), "rakuten series", len(series), "/", len(need))
