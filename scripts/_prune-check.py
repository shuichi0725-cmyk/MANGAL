#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""週次の R2 同期の前に「消えるページ」に理由が在るかを確かめる(読み取り専用・約20秒)。2026-12-27 新設。

  python scripts/_prune-check.py        # ビルドと postbuild の後、_r2sync.ps1 の前に1回

なぜ: 削除が上限(3,000件)を超える週は同期が削除だけ止まる。12/26・12/27 と2回続けて、一覧の突き合わせを手で書いていた。
見る物: 前回上げた物の台帳(.cache/r2-manifest.json)に在って、今回の out/ に無いファイル。
  - 作品・画集のページ = 転送(slug-aliases / url-moves)か、外した頁の台帳(pending-r2-prune.jsonl)のどちらかに必ず在る事
  - 転送先のページが今回の out/ に在る事
  - 作者のページ = その名前の作品が無くなると自然に消える。転送の無い物は数だけ出す(名前の直しで割れた疑いは一覧 .cache/prune-check.json で見る)
exit 0 = 理由の無い作品ページ 0・行き先の無い転送 0 / exit 1 = どちらかが在る(同期しない)
"""
import collections, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, "scripts")
sys.stdout.reconfigure(encoding="utf-8")
from _index_files import INDEX_FILES, VC_FILES  # noqa: E402

prev = json.load(open(".cache/r2-manifest.json", encoding="utf-8"))
prev = prev.get("keys", prev)
have = set(INDEX_FILES) | set(VC_FILES)
for d, _, fs in os.walk("out"):
    r = os.path.relpath(d, "out").replace("\\", "/")
    have.update(("" if r == "." else r + "/") + f for f in fs)
gone = sorted(k for k in prev if k not in have)

moves = json.load(open("data/seeds/url-moves.json", encoding="utf-8"))
for line in open("data/slug-aliases.yml", encoding="utf-8"):
    m = re.match(r"^(\S+):\s*(\S+)\s*$", line)
    if m:
        a, b = (x.strip("'\"") for x in m.groups())
        moves.setdefault("/manga/" + a, "/manga/" + b)
dropped = {json.loads(x)["slug"] for x in open("data/seeds/pending-r2-prune.jsonl", encoding="utf-8") if x.startswith("{") and '"slug"' in x}

kinds, no_reason, no_target, authors = collections.Counter(), [], [], []
for k in gone:
    top = k.split("/")[0] if "/" in k else "(直下)"
    if top not in ("manga", "art-books", "author"):
        kinds[top] += 1
        continue
    url = "/" + re.sub(r"\.(html|txt)$", "", k)
    if url in moves:
        why, to = "転送あり", moves[url]
        for _ in range(5):  # 転送先がさらに動いた時は最後まで追う(_gen-redirects.py と同じ考え)
            to = moves.get(to, to)
        if to.lstrip("/") + ".html" not in have:
            no_target.append((url, to))
    elif top == "manga" and url[7:] in dropped:
        why = "外した頁の台帳"
    elif top == "author":
        why = "転送なし(その名前の作品が無くなった)"
        authors.append(url)
    else:
        why = "★理由なし"
        no_reason.append(url)
    kinds[f"{top} {why}"] += 1

print(f"前回上げた物 {len(prev):,} / 今回 {len(have):,} / 消えるファイル {len(gone):,}")
for name, n in kinds.most_common():
    print(f"  {n:6,}  {name}")
json.dump({"gone": gone, "no_reason": sorted(set(no_reason)), "no_target": no_target, "authors": sorted(set(authors))},
          open(".cache/prune-check.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"理由の無い作品ページ {len(set(no_reason))} {sorted(set(no_reason))[:5]} / 行き先の無い転送 {len(no_target)} {no_target[:5]}")
if no_reason or no_target:
    print("NG = 同期しない。一覧 .cache/prune-check.json を見て、転送か台帳を足す")
    sys.exit(1)
if len(gone) > 2900:
    print(f"OK。ただし上限(3,000)に当たる → _r2sync.ps1 に -PruneMax {len(gone) + 100}")
else:
    print("OK = そのまま同期してよい")
