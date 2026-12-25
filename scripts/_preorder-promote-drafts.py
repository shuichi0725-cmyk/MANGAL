#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""予約ドラフトの本番化 (= 2026-07-06。ユーザ確認GO後に実行)

previewドラフト(.preview-data/manga or .cache/preorders/drafts)を本番へ:
  1. data/seeds/preorder-pages/<slug>.yml  = git追跡の恒久保管庫(フルpromoteでも消えない=promote合流結線済)
  2. data/manga.v2/<slug>.yml              = 即時公開
  3. reflect(索引+push)は呼び出し側で(変更slugを列挙して _reflect-targeted.py --only)
ゲート: _preorder_draft注記を除去して出荷 / 既存slug衝突はskip+警告 / kana照合statusを注記に記録。
使い方: python scripts/_preorder-promote-drafts.py --slugs a,b,c | --class new1a|new1b|exmid [--from-staging]
"""
import argparse, glob, json, os, shutil, sys
sys.stdout.reconfigure(encoding="utf-8")
import yaml
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PP = os.path.join(ROOT, "data", "seeds", "preorder-pages")
os.makedirs(PP, exist_ok=True)

ap = argparse.ArgumentParser()
ap.add_argument("--slugs")
ap.add_argument("--slugs-file", help="対象slugを1行1件で書いたファイル(★Windowsコマンドライン長制限対策 2026-07-14)")
ap.add_argument("--class", dest="klass", choices=["new1a", "new1b", "exmid"])
ap.add_argument("--from-staging", action="store_true", help="ソース=.cache/preorders/drafts (previewに入れていない分)")
a = ap.parse_args()

src_dir = os.path.join(ROOT, ".cache", "preorders", "drafts") if a.from_staging else os.path.join(ROOT, ".preview-data", "manga")
targets = set()
if a.slugs_file:
    targets = {s.strip() for s in open(a.slugs_file, encoding="utf-8") if s.strip()}
elif a.slugs:
    targets = {s.strip() for s in a.slugs.split(",")}
elif a.klass:
    made = json.load(open(os.path.join(ROOT, ".cache", "preorders", f"preview-made-{'exmid' if a.klass=='exmid' else a.klass}.json"), encoding="utf-8"))
    targets = set(made)
else:
    print("--slugs か --class を指定"); sys.exit(1)

# kana照合status(注記用)
kstat = {}
pend = os.path.join(ROOT, "data", "seeds", "rakuten-kana-pending.jsonl")
if os.path.exists(pend):
    for l in open(pend, encoding="utf-8"):
        r = json.loads(l)
        kstat[r.get("slug")] = r.get("status")

# ★外すと決めた本は本番化しない(2026-12-24): 麻雀コンボ理論は 7/18 に外したのに、preview に残ったドラフトを
#   一括で本番化した時に戻った。恒久除外簿 preorder-deny.jsonl を ISBN で見て止める(日次の増加分ゲートは題だけを見る)。
deny = {}
_dp = os.path.join(ROOT, "data", "seeds", "preorder-deny.jsonl")
if os.path.exists(_dp):
    for l in open(_dp, encoding="utf-8"):
        if l.strip():
            r = json.loads(l)
            if r.get("isbn13"):
                deny[str(r["isbn13"])] = str(r.get("reason", ""))[:60]

pub_names = {k: (v or {}).get("name") or k for k, v in
             (yaml.safe_load(open(os.path.join(ROOT, "data", "publishers.yml"), encoding="utf-8")) or {}).items()}

done = skip = 0
promoted = []
for slug in sorted(targets):
    src = os.path.join(src_dir, f"{slug}.yml")
    if not os.path.exists(src):
        print(f"  skip(ドラフト無): {slug}"); skip += 1; continue
    dst_v2 = os.path.join(ROOT, "data", "manga.v2", f"{slug}.yml")
    if os.path.exists(dst_v2):
        print(f"  skip(本番に既存slug): {slug}"); skip += 1; continue
    d = yaml.safe_load(open(src, encoding="utf-8"))
    _ng = [str(v.get("isbn13")) for e in d.get("editions") or [] for v in e.get("volumes") or [] if str(v.get("isbn13")) in deny]
    if _ng:
        print(f"  skip(恒久除外簿): {slug} {_ng[0]} {deny[_ng[0]]}"); skip += 1; continue
    meta = d.pop("_preorder_draft", {}) or {}
    # ★由来は実際の出所で書く(2026-07-27): 予約ドラフト以外(日次蒸留BのNDL新着頁など)も
    #   このscriptで本番化するため、meta無しを一律"rakuten-preorder"と書くと来歴が嘘になる。
    origin = f"rakuten-preorder {meta.get('class','')}" if meta else "ndl-distill"
    d["_note_origin"] = f"{origin} promoted={__import__('datetime').date.today().isoformat()} kana={kstat.get(slug,'?')}"
    body = yaml.dump(d, allow_unicode=True, sort_keys=False, width=200)
    open(os.path.join(PP, f"{slug}.yml"), "w", encoding="utf-8").write(body)
    # ★版の出版社はページにそのまま出る = 内部の印(kodansha 等)のまま写さず、社の名前にする(2026-12-25・
    #   反映を通るまで「出版社: hakusensha」と出ていた。実測256頁)。種(preorder-pages)は印のまま=promote が引く。
    for _e in d.get("editions") or []:
        _e["publisher"] = pub_names.get(_e.get("publisher"), _e.get("publisher"))
    open(dst_v2, "w", encoding="utf-8").write(yaml.dump(d, allow_unicode=True, sort_keys=False, width=200))
    promoted.append(slug)
    done += 1
json.dump(promoted, open(os.path.join(ROOT, ".cache", "preorders", "last-promoted.json"), "w"))
print(f"本番化 {done} / skip {skip} → 次: _reflect-targeted.py --only <slugs> --push (一覧=.cache/preorders/last-promoted.json)")
