#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""改名で届かなくなった seed キーを、今の頁のキーへ移す (2026-12-11 新設)。

★なぜ要るか: 頁を改名すると(例 2026-08-10 年サフィックス無印化 754件)、旧名で書かれた seed が
  エラーも警告も出さずに効かなくなる。検出器 #37 `_audit-seed-key-reach.py` の UNREACHED / AMBIGUOUS
  のうち「頁は改名されて生きているのに、今の名前に値が無い」ものだけを拾い、今の名前へ移す。
  実害例(2026-12-11): S級鑑定士=完結なのに連載中 / ジャンル・要素・あらすじ・キャッチの欠け。

★promote の引き方は変えない(seed のキーを今の名前に揃えるだけ)。理由 = 引き方が seed ごとに4通りあり、
  転送表(slug-aliases)を一律で足すと、統合で消した別頁の値まで拾うおそれがあるため。

対象外(自動で移さない):
  - edition-overrides.json(版の組み方=1件ずつ人が見る)
  - 今の名前に値が既に在るもの(旧キーは残骸。消さない)
  - AMBIGUOUS で、キーと同名の SRC 頁が今も公開されているもの(どちらの頁の値か人が見る)

使い方:
  python scripts/_seed-rekey-renamed.py            # 候補表 docs/production-diagnostics/seed-rekey-renamed.tsv
  python scripts/_seed-rekey-renamed.py --apply    # 候補を移す(旧キー→今のキー。控え .cache/seed-rekey-bak-<日付>/ + 台帳)
  先に _audit-seed-key-reach.py を回して seed-key-reach.tsv を新しくしておくこと。
"""
from __future__ import annotations

import datetime
import glob
import json
import os
import re
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
S = ROOT / "data" / "seeds"
REACH = ROOT / "docs" / "production-diagnostics" / "seed-key-reach.tsv"
OUT = ROOT / "docs" / "production-diagnostics" / "seed-rekey-renamed.tsv"
LEDGER = S / "seed-key-reach-changelog.jsonl"

# seed → (引き方, 形式)。形式: json=dictのjson / list:<top>:<field> = yamlのリスト(slug欄) / map:<top> = yamlのdict
SEEDS = {
    "catch-ja.json": ("src", "json"),
    "synopsis-slug-ja.json": ("src", "json"),
    "distill-synopsis-2026.json": ("src", "json"),
    "genre-enrich-2425.json": ("src", "json"),
    "tags-enrich-2425.json": ("src", "json"),
    "genre-rakuten.yml": ("src", "list:additions:slug"),
    "tag-rakuten.yml": ("src", "list:additions:slug"),
    "status-corrections.yml": ("pub", "map:corrections"),
    "genre-append.yml": ("both", "list:additions:slug"),
}


# ★人が見て「移さない」と決めたもの (seed, 旧キー) → 理由
SKIP: dict = {
    # (旧例) ("tag-rakuten.yml", "rin"): ハロルド作石『RiN』の要素が新井英樹『RIN』頁に届く形だった
    #   → 2026-12-11 RiN を独立頁(rin-sakuishi2013)に分けて解消=キー rin は今の SRC で正しく届く
    ("status-corrections.yml", "hayate-no-gotoku-kanzenban"):
        "完全版(2026完結)の完結年。本編ハヤテのごとく!(2017完結)へ移すと完結年を誤る(2026-12-13)",
    ("synopsis-slug-ja.json", "aizouban-sora-wa-akai-kawa-no-hotori"):
        "愛蔵版頁の残骸。本編頁には別層の正しいあらすじが出ている=移すと差し替わるだけ(2026-12-13)",
    ("genre-enrich-2425.json", "aizouban-sora-wa-akai-kawa-no-hotori"):
        "愛蔵版頁の残骸。本編頁は AniList 由来のジャンルが在る(2026-12-13)",
}


def live_pages():
    """公開中の頁: 公開slug → SRC stem / SRC stem → (公開slug, 題, 筆頭著者)"""
    pub2src, info = {}, {}
    for f in glob.glob(str(ROOT / "data" / "manga.v2" / "*.yml")):
        stem = os.path.basename(f)[:-4]
        with open(f, encoding="utf-8") as fh:
            h = fh.read(3000)
        m = re.search(r"^slug: (.*)$", h, re.M)
        pub = m.group(1).strip("'\"") if m else stem
        t = re.search(r"^title: (.*)$", h, re.M)
        a = re.search(r"^- name: (.*)$", h, re.M)
        pub2src[pub] = stem
        info[stem] = (pub, t.group(1) if t else "", a.group(1) if a else "")
    return pub2src, info


def resolve(al, k):
    seen = set()
    while k in al and k not in seen:
        seen.add(k)
        k = al[k]
    return k


def load_seed(name):
    mode, fmt = SEEDS[name]
    p = S / name
    if fmt == "json":
        return json.loads(p.read_text(encoding="utf-8"))
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def keys_of(name, d):
    mode, fmt = SEEDS[name]
    if fmt == "json":
        return d
    if fmt.startswith("map:"):
        return d.get(fmt.split(":")[1]) or {}
    _, top, field = fmt.split(":")
    out = {}
    for e in d.get(top) or []:
        if isinstance(e, dict) and e.get(field):
            out.setdefault(str(e[field]), []).append(e)
    return out


def candidates():
    al = yaml.safe_load((ROOT / "data" / "slug-aliases.yml").read_text(encoding="utf-8")) or {}
    pub2src, info = live_pages()
    rows = [l.rstrip("\n").split("\t") for l in REACH.open(encoding="utf-8") if not l.startswith("class")]
    cache, out = {}, []
    for r in rows:
        cls, seed, key = r[0], r[1], r[2]
        note = r[3] if len(r) > 3 else ""
        if cls not in ("UNREACHED", "AMBIGUOUS") or seed not in SEEDS:
            continue
        if seed not in cache:
            cache[seed] = keys_of(seed, load_seed(seed))
        kd = cache[seed]
        mode = SEEDS[seed][0]
        if cls == "AMBIGUOUS":
            m = re.search(r"改名頁 (\S+) には", note)
            src = m.group(1) if m else ""
            if key in info:
                out.append(("HOLD", seed, key, src, "キーと同名のSRC頁が公開中=どちらの頁の値か要確認", info.get(src, ("", "", ""))))
                continue
        else:
            fin = resolve(al, key)
            src = pub2src.get(fin, "")
            if not src:
                continue  # 改名先も無い = 残骸
        if src not in info:
            continue
        pub = info[src][0]
        tgt = src if mode == "src" else pub
        # ★AMBIGUOUS は公開slug==旧キーそのもの(=別頁のSRC名と同じなので promote は公開slugで引かない)→ SRC だけ見る
        if src in kd or (cls != "AMBIGUOUS" and pub in kd):
            continue  # 今の名前(SRC/公開slug のどちらか)に値が在る = 旧キーは残骸(保守側=移さない)
        if (seed, key) in SKIP:
            out.append(("SKIP", seed, key, tgt, SKIP[(seed, key)], info[src]))
            continue
        out.append(("MOVE", seed, key, tgt, "", info[src]))
    return out, cache


def value_str(seed, kd, key):
    v = kd.get(key)
    if isinstance(v, list) and v and isinstance(v[0], dict):
        v = [{kk: vv for kk, vv in e.items() if kk in ("genres", "tags", "add")} for e in v]
    return json.dumps(v, ensure_ascii=False)[:160]


def main():
    out, cache = candidates()
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        f.write("action\tseed\told_key\tnew_key\tnote\ttitle\tauthor\tvalue\n")
        for a, seed, key, tgt, note, inf in out:
            f.write("\t".join([a, seed, key, tgt, note, inf[1], inf[2], value_str(seed, cache[seed], key)]) + "\n")
    from collections import Counter
    print(Counter((a, s) for a, s, *_ in out))
    print(f"→ {OUT.relative_to(ROOT)} ({len(out)} 行)")
    if "--apply" in sys.argv[1:]:
        apply([o for o in out if o[0] == "MOVE"])


def apply(moves):
    today = datetime.date.today().isoformat()
    bak = ROOT / ".cache" / f"seed-rekey-bak-{today}"
    bak.mkdir(parents=True, exist_ok=True)
    by_seed = {}
    for _, seed, key, tgt, _n, _i in moves:
        by_seed.setdefault(seed, []).append((key, tgt))
    log = []
    for seed, pairs in by_seed.items():
        p = S / seed
        shutil.copy(p, bak / seed)
        mode, fmt = SEEDS[seed]
        raw = p.read_text(encoding="utf-8")
        if fmt == "json":
            d = json.loads(raw)
            for key, tgt in pairs:
                d[tgt] = d.pop(key)
                log.append((seed, key, tgt, d[tgt]))
            s = json.dumps(d, ensure_ascii=False)
            p.write_text(s + ("\n" if raw.endswith("\n") else ""), encoding="utf-8", newline="\n")
        else:
            # ★yaml は書き直さず行の置換だけ(コメント・並び・引用を壊さない)
            for key, tgt in pairs:
                if fmt.startswith("map:"):
                    pat = re.compile(r"^(\s+)" + re.escape(key) + r":(\s)", re.M)
                    rep = lambda m: f"{m.group(1)}{tgt}:{m.group(2)}"  # noqa: E731
                else:
                    pat = re.compile(r"^(\s*-?\s*slug:\s*)['\"]?" + re.escape(key) + r"['\"]?\s*$", re.M)
                    rep = lambda m: f"{m.group(1)}{tgt}"  # noqa: E731
                raw, n = pat.subn(rep, raw)
                if n == 0:
                    sys.exit(f"★置換できない: {seed} {key}(何も書かずに止める前に、この seed は控えから戻す)")
                log.append((seed, key, tgt, f"{n}行"))
            p.write_text(raw, encoding="utf-8", newline="\n")
    with LEDGER.open("a", encoding="utf-8", newline="\n") as f:
        for seed, key, tgt, v in log:
            f.write(json.dumps({"slug": tgt, "op": "seed_rekey_renamed", "seed": seed, "before": key, "after": tgt,
                                "value": v, "at": today, "backup": str(bak.relative_to(ROOT)).replace("\\", "/"),
                                "note": "改名で旧名キーが頁に届いていなかった(_audit-seed-key-reach UNREACHED/AMBIGUOUS)→今の名前へ移した"},
                               ensure_ascii=False) + "\n")
    print(f"移した {len(log)} 件 → 控え {bak.relative_to(ROOT)} / 台帳 {LEDGER.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
