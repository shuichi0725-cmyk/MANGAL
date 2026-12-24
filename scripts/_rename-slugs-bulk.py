#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""公開slugの一括改名(2026-12-24 新設)。 入力 = 表(public_slug / new_slug 列のTSV。人が承認した物だけ)。

  python scripts/_rename-slugs-bulk.py <plan.tsv>                        # 試し(何も書かない)
  python scripts/_rename-slugs-bulk.py <plan.tsv> --apply --reason "…" --user-go "発話"   # 書く(控え .cache/slug-rename-bak-<日時>/ + 台帳)
適用後: _reflect-targeted.py --only-file <出力した stems> --commit-only
  python scripts/_rename-slugs-bulk.py <plan.tsv> --purge-index          # 索引に残った旧slugの行を消し、転送を作り直す

やること(頁の種類ごと):
  普通の頁        slug-overrides.yml に SRC名→新slug を足す(源頁のファイル名は変えない)
  改名済みの頁    その override の slug を新slugへ書き換える
  予約頁          preorder-pages/ は override が効かない → ファイル名と slug を変え、旧 manga.v2 を消す
共通: slug-aliases.yml に 旧→新。 新slugが転送元になっている古い行は消す(でないと生きた頁を飛ばす=循環)。
seed: SRC名でも引ける seed は promote が追従する(_seed_keys/_alias_expand)ので触らない。
      公開slugでしか引かない物(JSONL_PUB 等)と、SRC名≠旧公開slug の頁の分だけキーを付け替える。
"""
import argparse, csv, datetime, glob, gzip, io, json, os, re, shutil, subprocess, sys
import yaml
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT)
sys.stdout.reconfigure(encoding="utf-8")
S = "data/seeds/"
# 公開slugで引く追記型(1行1件・"slug" 欄)
JSONL_PUB = ["tameshiyomi-booklive.jsonl", "tameshiyomi-booklive-volumes.jsonl.gz", "status-booklive.jsonl", "manba-titleid.jsonl",
             "romcom-judged.jsonl", "kindle-asin.jsonl", "kindle-asin-review.jsonl", "volume-desc-ja.jsonl", "anime-season-links.jsonl",
             "anime-season-accepts.jsonl", "rakuten-kana-pending.jsonl"] + ["magazine-evidence/" + os.path.basename(p) for p in glob.glob(S + "magazine-evidence/*.jsonl")]
YML_SLUG = ["color-editions.yml", "sansedai-stock.yml", "featured-stock.yml"]   # 「slug: x」の行
JSON_PUB = ["element-hidden.json"]                                              # 公開slugだけで引く dict
# SRC名でも引ける = SRC名≠旧公開slug の頁だけ付け替える
JSON_BOTH = ["catch-ja.json", "synopsis-slug-ja.json", "distill-synopsis-2026.json", "genre-enrich-2425.json", "tags-enrich-2425.json",
             "tags-hide.json", "author-overrides.json", "isbn-fill.json", "edition-overrides.json", "anilist-synopsis-block.json", "author-reparse-2026.json"]
YML_BOTH = ["genre-rakuten.yml", "tag-rakuten.yml", "genre-append.yml", "volume-exclude.yml", "status-corrections.yml", "magazine-corrections.yml",
            "anime-adapted-overrides.yml", "extra-editions.yml", "imprint-demographic.yml", "author-role-corrections.yml"]


def rd(p):
    if p.endswith(".gz"):
        return gzip.open(p, "rt", encoding="utf-8", newline="").read()
    return io.open(p, encoding="utf-8", newline="").read()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("plan"); ap.add_argument("--apply", action="store_true")
    ap.add_argument("--purge-index", action="store_true"); ap.add_argument("--reason", default="")
    ap.add_argument("--user-go", default="", help="ユーザが改名を認めた発話の引用")
    a = ap.parse_args()
    D = {r["public_slug"]: r["new_slug"] for r in csv.DictReader(io.open(a.plan, encoding="utf-8"), delimiter="\t")}
    ix = json.load(io.open("data/manga-list-index.json", encoding="utf-8")); si = ix["f"].index("slug")
    pub = {r[si] for r in ix["d"]}
    if a.purge_index:
        left = sorted(o for o in D if o in pub)
        miss = [n for n in D.values() if n not in pub]
        print(f"索引に残る旧slug {len(left)} / 索引に無い新slug {len(miss)} {miss[:5]}")
        if miss:
            sys.exit("★新slugが索引に無い頁がある = 先に反映を終える")
        if left:
            f = ".cache/slug-rename-purge.txt"; io.open(f, "w", encoding="utf-8", newline="\n").write("\n".join(left) + "\n")
            subprocess.run([sys.executable, "scripts/_build-list-index.py", "data/manga.v2", "data", "--remove-file", f], check=True)
        subprocess.run([sys.executable, "scripts/_gen-redirects.py"], check=True)
        # 週次でしか作り直さない生成物に残る旧slug(値が "旧slug" の所だけ置き換え)。 コーナーの stock は _gen-corner-auto.py を全件で打つ
        for p in ("data/author-qid-hide.json", "data/zenshuu-view.json", "public/data/color-editions.json", "public/data/sansedai-log.json"):
            t = rd(p); n = [0]
            def rep(m):
                if m.group(1) in D: n[0] += 1; return '"' + D[m.group(1)] + '"'
                return m.group(0)
            t2 = re.sub(r'"([a-z0-9][a-z0-9-]*)"', rep, t); json.loads(t2)
            if n[0]: io.open(p, "w", encoding="utf-8", newline="").write(t2)
            print(f"  {p}: 置き換え {n[0]}")
        return
    # 公開slug → SRC名(manga.v2 の中身から)
    p2s = {}
    for p in glob.glob("data/manga.v2/*.yml"):
        with open(p, "rb") as f:
            m = re.search(rb"^slug:\s*['\"]?([^\s'\"]+)", f.read(4000), re.M)
        if m and m.group(1).decode() in D:
            p2s.setdefault(m.group(1).decode(), []).append(os.path.basename(p)[:-4])
    err = [f"頁が無い {o}" for o in D if o not in p2s] + [f"頁が複数 {o} {v}" for o, v in p2s.items() if len(v) > 1]
    err += [f"新slugが使用中 {o}->{n}" for o, n in D.items() if n in pub and n not in D]
    if len(set(D.values())) != len(D): err.append("新slugが重複")
    ovt = rd(S + "slug-overrides.yml"); ov = yaml.load(ovt, yaml.CSafeLoader)["overrides"]
    taken = {v["slug"] for k, v in ov.items() if isinstance(v, dict) and v.get("slug")}
    err += [f"新slugを別の override が使用 {n}" for n in D.values() if n in taken]
    if err:
        print("\n".join(err[:20])); sys.exit(f"★中止: {len(err)}件")
    pre, plain, upd = {}, {}, {}
    for o, n in D.items():
        st = p2s[o][0]
        if os.path.exists(f"{S}preorder-pages/{st}.yml"): pre[o] = n
        elif isinstance(ov.get(st), dict) and ov[st].get("slug"): upd[st] = (o, n)
        elif st in ov: sys.exit(f"★override に slug の無い項がある: {st}")
        elif st == o: plain[st] = n
        else: sys.exit(f"★SRC名と公開slugが違うのに override が無い: {st} / {o}")
    special = {**pre, **{o: n for o, n in upd.values()}}
    today = datetime.date.today().isoformat()
    W = {}   # path → 新しい中身
    lf = lambda t: "\r\n" if "\r\n" in t else "\n"
    e = lf(ovt); q = lambda s: f"'{s}'" if re.fullmatch(r"[\d.]+|\d[\d_e-]*|null|true|false|yes|no|on|off|y|n", s) else s
    blk = "".join(f"  {q(s)}:{e}    at: '{today}'{e}    reason: {json.dumps(a.reason, ensure_ascii=False)}{e}    slug: {q(n)}{e}" for s, n in sorted(plain.items()))
    t = ovt.replace(f"overrides:{e}", f"overrides:{e}" + blk, 1)
    for st, (o, n) in upd.items():
        t, c = re.subn(rf"(?m)^(  '?{re.escape(st)}'?:\r?\n(?:    .*\r?\n)*?    slug: )\S+", lambda m: m.group(1) + q(n), t); assert c == 1, st
    chk = yaml.load(t, yaml.CSafeLoader)["overrides"]
    assert all(chk[s]["slug"] == n for s, n in plain.items()) and all(chk[s]["slug"] == n for s, (_, n) in upd.items()) and len(chk) == len(ov) + len(plain)
    W[S + "slug-overrides.yml"] = t
    at = rd("data/slug-aliases.yml"); e = lf(at); news = set(D.values()); keep, gone = [], {}
    for l in at.split(e):
        m = re.match(r"^['\"]?([^\s:'\"]+)['\"]?:\s*(.+)$", l)
        if m and not l.startswith("#") and (m.group(1) in news or m.group(1) in D): gone[m.group(1)] = m.group(2).strip()
        else: keep.append(l)
    while keep and not keep[-1]: keep.pop()
    W["data/slug-aliases.yml"] = e.join(keep + [f"{o}: {n}" for o, n in sorted(D.items())]) + e
    cnt = {}
    def put(p, t2, n):
        if n: W[p] = t2; cnt[os.path.basename(p)] = n
    for f in JSONL_PUB:
        if not os.path.exists(S + f): continue
        n = [0]
        def rep(m):
            if m.group(2) in D: n[0] += 1; return m.group(1) + D[m.group(2)] + '"'
            return m.group(0)
        put(S + f, re.sub(r'("slug": ?")([^"]+)"', rep, rd(S + f)), n[0])
    for f in YML_SLUG:
        n = [0]
        def rep(m):
            if m.group(2) in D: n[0] += 1; return m.group(1) + D[m.group(2)] + m.group(3)
            return m.group(0)
        put(S + f, re.sub(r"(?m)^([ -]*slug: ['\"]?)([a-z0-9-]+)(['\"]?\r?)$", rep, rd(S + f)), n[0])
    def jkeys(f, M):
        if not os.path.exists(S + f): return
        t = rd(S + f); d0 = json.loads(t); n = 0
        for o, nw in M.items():
            if o in d0 and nw not in d0:
                t, c = re.subn(rf'(?m)^(\s*){re.escape(json.dumps(o))}(\s*:|,?\r?$)', lambda m: m.group(1) + json.dumps(nw) + m.group(2), t, count=1)
                if not c: t, c = re.subn(rf'([{{,\[]\s*){re.escape(json.dumps(o))}(\s*[:,\]])', lambda m: m.group(1) + json.dumps(nw) + m.group(2), t, count=1)
                assert c == 1, (f, o); n += 1
        assert len(json.loads(t)) == len(d0); put(S + f, t, n)
    for f in JSON_PUB: jkeys(f, D)
    for f in JSON_BOTH: jkeys(f, special)
    for f in YML_BOTH:
        if not os.path.exists(S + f): continue
        t = rd(S + f); n = 0
        for o, nw in special.items():
            t, c = re.subn(rf"(?m)^(\s*(?:- )?(?:slug: )?['\"]?){re.escape(o)}(['\"]?:?\s*(?:#.*)?\r?)$", lambda m: m.group(1) + nw + m.group(2), t); n += c
        put(S + f, t, n)
    t = rd(S + "page-dedup.yml"); n = [0]
    def rep(m):
        if m.group(2) in D: n[0] += 1; return m.group(1) + D[m.group(2)] + m.group(3)
        return m.group(0)
    put(S + "page-dedup.yml", re.sub(r"(?m)^(\s*canonical: ['\"]?)([a-z0-9-]+)(['\"]?\r?)$", rep, t), n[0])
    stems = sorted(list(plain) + list(upd) + list(pre.values()))
    print(f"改名 {len(D)} = 普通 {len(plain)} / 改名済みの頁 {len(upd)} / 予約頁 {len(pre)}")
    print(f"転送: 追加 {len(D)} / 逆向きの古い行を外す {len(gone)}(うち行き先が別の頁: { {k: v for k, v in gone.items() if D.get(v) != k} })")
    print("付け替え:", cnt)
    if not a.apply: print("(試し。 適用は --apply --reason)"); return
    if not a.reason: sys.exit("--reason が要る")
    # ★2026-12-24 ユーザ裁定: 公開済みの slug は変えない(例外 = slug に巻数が入っている物だけ)
    if not a.user_go: sys.exit("★中止: 公開済みの slug は変更しない決まり(例外=巻数入り)。 ユーザがこの改名を認めた時だけ --user-go \"発話の引用\"")
    bak = f".cache/slug-rename-bak-{datetime.datetime.now():%Y%m%d-%H%M%S}"
    for p in list(W) + [f"{S}preorder-pages/{o}.yml" for o in pre] + [f"data/manga.v2/{o}.yml" for o in pre]:
        os.makedirs(os.path.join(bak, os.path.dirname(p)), exist_ok=True); shutil.copy2(p, os.path.join(bak, p))
    for p, t in W.items():
        if p.endswith(".gz"):
            with open(p, "wb") as fo, gzip.GzipFile(fileobj=fo, mode="wb", mtime=0) as g: g.write(t.encode("utf-8"))
        else: io.open(p, "w", encoding="utf-8", newline="").write(t)
    for o, n in pre.items():
        t, c = re.subn(rf"(?m)^slug: ['\"]?{re.escape(o)}['\"]?", f"slug: {n}", rd(f"{S}preorder-pages/{o}.yml")); assert c == 1, o
        io.open(f"{S}preorder-pages/{n}.yml", "w", encoding="utf-8", newline="").write(t); os.remove(f"{S}preorder-pages/{o}.yml")
        os.replace(f"data/manga.v2/{o}.yml", f"data/manga.v2/{n}.yml")
    # 予約頁の AniList 結線は .cache の表に「preorder:<ファイル名>」で入っている(付け替えないとジャンル・別名が消える 2026-12-24 実踏)
    mp = ".cache/anilist-enrich-map.json"
    if pre and os.path.exists(mp):
        em = json.load(io.open(mp, encoding="utf-8")); shutil.copy2(mp, bak)
        for o, n in pre.items():
            if "preorder:" + o in em: em["preorder:" + n] = em.pop("preorder:" + o)
        io.open(mp + ".tmp", "w", encoding="utf-8", newline="\n").write(json.dumps(em, ensure_ascii=False)); os.replace(mp + ".tmp", mp)
    with io.open(S + "slug-rename-changelog.jsonl", "a", encoding="utf-8", newline="\n") as f:
        for o, n in D.items():
            f.write(json.dumps({"op": "slug_rename_bulk", "slug": n, "before": o, "after": n, "src": n if o in pre else p2s[o][0],
                                "alias_removed": gone.get(n), "reason": a.reason, "at": today, "backup": bak}, ensure_ascii=False) + "\n")
    io.open(".cache/slug-rename-stems.txt", "w", encoding="utf-8", newline="\n").write("\n".join(stems) + "\n")
    print(f"適用した。 控え {bak} / 反映対象 .cache/slug-rename-stems.txt ({len(stems)})")


if __name__ == "__main__":
    main()
