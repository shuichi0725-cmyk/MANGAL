"""webpack 起動ファイルの名前を「意味が同じなら同じ名前」にする(2026-12-07 新設)。

困りごと(実験 = 記憶 r2_full_put_cause_webpack_runtime):
  next build の起動ファイル `_next/static/chunks/webpack-<指紋>.js` は、中の `{8068:0,7553:0,...}`
  (最初から読み込み済みの番号の一覧)の**並び順がビルドごとに揺れる**。意味は同じなのに指紋が変わり、
  その名前が全 HTML に入っているので、コードを変えなくても毎回 全HTML(約9.5万頁)を R2 に上げ直していた。

やること(ビルドの後・同期の前に1回):
  ① 起動ファイルの中身のうち `{数字:0,数字:0,...}` の並びだけを数字順に並べた形で MD5 を取り、
     その先頭16桁で名前を付け直す(★ファイルの中身は書き換えない)。
  ② out/ の .html にある旧名を新名へ置き換える(参照は HTML だけ = 2026-12-07 全ファイル grep で確認)。
  ★キャッシュの仕組みは今のまま(名前が変われば別ファイル・immutable)。意味が同じなら同じ名前=
    中身のバイトが並び順だけ違っても害はない。部分デプロイ(差分反映・機能蒸留)も、古い頁は古い名前を参照し続ける。
  ★起動ファイルが1つでない/形が想定外 → 何もしない(従来どおり = 全頁が変わるだけで壊れはしない)。

使用: python scripts/_stable_runtime_name.py [out_dir]   (既定 out/)
道具から: import _stable_runtime_name as S; S.apply("out")
"""
import hashlib
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SET = re.compile(r"\{(\d+:0(?:,\d+:0)+)\}")
_NAME = re.compile(r"^webpack-([0-9a-f]{16})\.js$")


def normalized_hash(js: str) -> str:
    def sort_set(m):
        items = sorted(m.group(1).split(","), key=lambda kv: int(kv.split(":")[0]))
        return "{" + ",".join(items) + "}"
    return hashlib.md5(_SET.sub(sort_set, js).encode("utf-8")).hexdigest()[:16]


def apply(out_dir: str = None) -> str:
    out_dir = out_dir or os.path.join(ROOT, "out")
    cdir = os.path.join(out_dir, "_next", "static", "chunks")
    if not os.path.isdir(cdir):
        return "起動ファイル名: out に _next が無い → 何もしない"
    found = [f for f in os.listdir(cdir) if _NAME.match(f)]
    if len(found) != 1:
        return f"起動ファイル名: webpack-*.js が {len(found)} 個 → 何もしない(従来どおり)"
    old = found[0]
    js = open(os.path.join(cdir, old), encoding="utf-8").read()
    if not _SET.search(js):
        return f"起動ファイル名: {old} に番号の一覧が見つからない → 何もしない(従来どおり)"
    new = f"webpack-{normalized_hash(js)}.js"
    if new == old:
        return f"起動ファイル名: {old} は既に安定名"
    ob, nb = old.encode(), new.encode()
    # ★先に新名の写しを作る(書き換えの途中で失敗しても、旧名・新名どちらを参照する頁も壊れない)
    import shutil
    shutil.copyfile(os.path.join(cdir, old), os.path.join(cdir, new))
    paths = [os.path.join(dp, f) for dp, _dn, fs in os.walk(out_dir) for f in fs if f.endswith(".html")]

    def fix(p):
        with open(p, "rb") as fh:
            b = fh.read()
        if ob not in b:
            return 0
        with open(p, "wb") as fh:
            fh.write(b.replace(ob, nb))
        return 1
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=16) as ex:
        n = sum(ex.map(fix, paths, chunksize=256))
    # ★参照の書き換えが全部済んでから旧名を消す
    os.remove(os.path.join(cdir, old))
    return f"起動ファイル名: {old} → {new}(HTML {n} 件の参照を書き換え)"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(apply(sys.argv[1] if len(sys.argv) > 1 else None))
