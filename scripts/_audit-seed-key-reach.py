#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""seed キーが頁に届いているかの検出器 (2026-12-06 新設 / 月次サニティ #37)。

★なぜ要るか (= docs/spec-page-field-origins.md 問題1〜3):
  頁には名前が2つある = SRC slug(源頁のファイル名) と 公開 slug(slug-overrides.yml で改名した後)。
  slug をキーにする seed は約20本あり、どちらの名前で引くかが seed ごとにばらばらだった。
  そのため改名頁(約2,000枚)で「seed に書いたのにエラーも警告も出ずに効かない」型が起きていた。
  実測 2026-12-06: volume-exclude 3件(花の慶次 v20・カムイ外伝2冊が本番に残存)/
  author-overrides 9件(ゲーム屋ブッちゃけライフ=本番 (unknown))/ catch・synopsis・genre-enrich 各44〜46件。
  promote は同日 `_seed_keys`(SRC→公開slug の順)と `_alias_expand` に統一した。この検出器はその番人。

★promote の引き方(この表を変えたら promote も直す。逆も同じ):
  SRC 系  = SRC slug を先に、無ければ公開 slug。ただし公開 slug が別の頁の SRC 名と同じなら公開 slug では引かない
  公開系  = 公開 slug。旧名(改名前の SRC)で書かれたキーも `_alias_expand` で届く

出す class:
  UNREACHED  … どの頁にも届かないキー(drop した頁の残骸が大半。新規増加を見る)
  SHADOWED   … SRC 名と公開 slug の両方にキーがあり値が違う = 公開 slug 側は使われない(どちらを残すか人が決める)
  AMBIGUOUS  … 公開 slug が別の頁の SRC 名と同じ(無印の付け替え)= その SRC 頁にだけ効く。改名頁向けに書いたつもりなら届いていない

使い方:
  python scripts/_audit-seed-key-reach.py          # 集計を表示 + TSV
  python scripts/_audit-seed-key-reach.py --list   # 行も表示
"""
from __future__ import annotations

import glob
import json
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
S = ROOT / "data" / "seeds"
OUT = ROOT / "docs" / "production-diagnostics" / "seed-key-reach.tsv"


def _yl(f):
    p = S / f
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.exists() else {}


def _js(f):
    p = S / f
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def _list_by(f, top, field, val=None):
    out = {}
    for e in (_yl(f).get(top) or []):
        if isinstance(e, dict) and e.get(field):
            out.setdefault(e[field], []).append(e.get(val) if val else e)
    return out


def _canonical():
    out = {}
    for p in sorted((S / "edition-canonical").glob("*.yml")):
        d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
        if d.get("slug"):
            out[d["slug"]] = p.name
    return out


# (seed 名, 引き方, 読み込み)   ★promote の引き方と一致させる
SEEDS = [
    ("catch-ja.json", "src", lambda: _js("catch-ja.json")),
    ("synopsis-slug-ja.json", "src", lambda: _js("synopsis-slug-ja.json")),
    ("distill-synopsis-2026.json", "src", lambda: _js("distill-synopsis-2026.json")),
    ("anilist-synopsis-block.json", "src", lambda: {k: 1 for k in (_js("anilist-synopsis-block.json") or [])}),
    ("author-reparse-2026.json", "src", lambda: _js("author-reparse-2026.json")),
    ("genre-enrich-2425.json", "src", lambda: _js("genre-enrich-2425.json")),
    ("tags-enrich-2425.json", "src", lambda: _js("tags-enrich-2425.json")),
    ("anime-adapted-overrides.yml", "src", lambda: {k: 1 for k in (_yl("anime-adapted-overrides.yml").get("false_slugs") or [])}),
    ("genre-rakuten.yml", "src", lambda: _list_by("genre-rakuten.yml", "additions", "slug", "genres")),
    ("tag-rakuten.yml", "src", lambda: _list_by("tag-rakuten.yml", "additions", "slug", "tags")),
    ("volume-exclude.yml", "src", lambda: _list_by("volume-exclude.yml", "excludes", "slug", "isbn13")),
    ("extra-editions.yml", "src", lambda: _yl("extra-editions.yml").get("extra") or {}),
    ("ebook-only-volumes.yml", "src", lambda: _yl("ebook-only-volumes.yml").get("works") or {}),
    ("edition-canonical/", "src", _canonical),
    ("edition-overrides.json", "pub", lambda: _js("edition-overrides.json")),
    ("status-corrections.yml", "pub", lambda: _yl("status-corrections.yml").get("corrections") or {}),
    ("isbn-fill.json", "pub", lambda: _js("isbn-fill.json")),
    ("author-overrides.json", "pub", lambda: _js("author-overrides.json")),
    ("magazine-corrections.yml", "pub", lambda: _yl("magazine-corrections.yml").get("corrections") or {}),
    ("genre-append.yml", "both", lambda: _list_by("genre-append.yml", "additions", "slug", "add")),
    ("tags-hide.json", "both", lambda: _js("tags-hide.json")),
]


def main():
    show = "--list" in sys.argv
    ovr = {k: v["slug"] for k, v in ((_yl("slug-overrides.yml").get("overrides")) or {}).items()
           if isinstance(v, dict) and v.get("slug")}
    stems = {Path(p).stem for p in glob.glob(str(ROOT / "data" / "manga" / "*.yml"))}
    stems |= {Path(p).stem for p in glob.glob(str(S / "source-pages" / "*.yml"))}
    stems |= {Path(p).stem for p in glob.glob(str(S / "preorder-pages" / "*.yml"))}
    renamed = {k: v for k, v in ovr.items() if k != v and k in stems}
    pub_ok = {v: k for k, v in renamed.items() if v not in stems}      # 公開slug → SRC(取り違えなし)
    ambig = {v: k for k, v in renamed.items() if v in stems}           # 公開slug = 別頁の SRC 名
    public = (stems - set(renamed)) | set(renamed.values())

    rows = []
    print(f"源頁 {len(stems):,} / 改名頁 {len(renamed):,}(うち公開slugが別頁のSRC名と同じ {len(ambig)})")
    print(f"{'seed':32s} {'引き方':5s} {'キー':>7s} {'UNREACHED':>10s} {'SHADOWED':>9s} {'AMBIGUOUS':>10s}")
    for name, mode, load in SEEDS:
        try:
            d = load() or {}
        except Exception as e:  # noqa: BLE001
            print(f"  ! {name}: 読めない {e}")
            continue
        un = sh = am = 0
        for k in d:
            k = str(k)
            if mode == "src":
                ok = k in stems or k in pub_ok
            elif mode == "pub":
                ok = k in public or k in renamed
            else:
                ok = k in stems or k in public
            if not ok:
                un += 1
                rows.append(("UNREACHED", name, k, ""))
            if mode == "src" and k in pub_ok and pub_ok[k] in d and d[pub_ok[k]] != d[k]:
                sh += 1
                rows.append(("SHADOWED", name, k, f"SRC={pub_ok[k]} の値が使われる"))
            if mode == "src" and k in ambig:
                am += 1
                rows.append(("AMBIGUOUS", name, k, f"SRC頁 {k} に効く(改名頁 {ambig[k]} には届かない)"))
        print(f"{name:32s} {mode:5s} {len(d):7,d} {un:10,d} {sh:9,d} {am:10,d}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        f.write("class\tseed\tkey\tnote\n")
        for r in sorted(rows):
            f.write("\t".join(r) + "\n")
    from collections import Counter
    c = Counter(r[0] for r in rows)
    print(f"\n計: UNREACHED {c['UNREACHED']:,} / SHADOWED {c['SHADOWED']:,} / AMBIGUOUS {c['AMBIGUOUS']:,}  → {OUT.relative_to(ROOT)}")
    if show:
        for r in sorted(rows):
            if r[0] != "UNREACHED":
                print("  " + "\t".join(r))


if __name__ == "__main__":
    main()
