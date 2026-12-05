#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AniList和訳あらすじを「本体でない頁」へ流さないための遮断表を作る (= こわい本型 2026-12-05)。

型: 1つの anilist_id を複数の頁が共有している(扇形型・誤リンク)と、 synopsis-ja.json(aidキー)の
あらすじが全頁に同じ文で出る。 楳図かずおこわい本は13頁に「鏡」「悪魔の復讐」の同じ紹介が出ていた
(= 各巻は別の本)。 機動戦士ガンダム/Zガンダム に F90 のあらすじ、 等の誤リンクも同じ穴から出る。

判定 (= 機械のみ・AIなし):
  - 入力 = docs/production-diagnostics/anilist-id-dup.tsv (= _audit-anilist-id-dup.py の出力)
           + AniList dump の題 (native/romaji/english/synonyms)
  - 頁題を正規化して AniList の題のどれかと一致する頁 = 本体 (owner)。
  - 組に本体が1頁以上あり、 かつ本体でない頁がある → 本体でない頁を遮断。
  - 本体が見つからない組 / 全頁が本体 (同題) の組 = 触らない (= 判断材料がない・A型は別の是正)。
遮断の効果 = promote が その頁に AniList 和訳あらすじを入れない (anilist_id・ジャンル・タグ等はそのまま)。
頁ごとのあらすじ (synopsis-slug-ja) があればそれが出る。 無ければ空 (= 別の本のあらすじを出すより正確)。

出力: data/seeds/anilist-synopsis-block.json  {slug: {"aid":..., "owner": [...], "anilist_title": ...}}
      docs/production-diagnostics/anilist-synopsis-block-noowner.tsv (= 本体不明で触らなかった組)
使い方: python scripts/_audit-anilist-id-dup.py && python scripts/_gen-anilist-synopsis-block.py [--apply]
        (--apply 無し = 件数と差分だけ表示・書かない)
"""
import ast, collections, csv, gzip, io, json, os, re, sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUP = os.path.join(ROOT, "docs", "production-diagnostics", "anilist-id-dup.tsv")
DUMP = os.path.join(ROOT, ".cache", "anilist-manga-dump-v3.jsonl.gz")
SYN = os.path.join(ROOT, "data", "seeds", "synopsis-ja.json")
OUT = os.path.join(ROOT, "data", "seeds", "anilist-synopsis-block.json")
NOOWN = os.path.join(ROOT, "docs", "production-diagnostics", "anilist-synopsis-block-noowner.tsv")

_STRIP = re.compile(r"[\s・･!！?？〜～~\-ー‐―—:：.,、。☆★♪❤()（）「」『』〈〉《》〔〕\[\]【】○@＠'\"]")


def norm(x):
    return _STRIP.sub("", x or "").lower()


def main():
    apply = "--apply" in sys.argv
    rows = list(csv.DictReader(open(DUP, encoding="utf-8"), delimiter="\t"))
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r["aid"]].append(r)
    syn = json.load(open(SYN, encoding="utf-8"))
    titles = {}
    with gzip.open(DUMP, "rt", encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            aid = str(d.get("id"))
            if aid not in groups:
                continue
            t = d.get("title") or {}
            t = ast.literal_eval(t) if isinstance(t, str) else t
            s = d.get("synonyms") or []
            s = ast.literal_eval(s) if isinstance(s, str) else s
            titles[aid] = [x for x in [t.get("native"), t.get("romaji"), t.get("english")] + list(s) if x]

    block, noowner, stat = {}, [], collections.Counter()
    for aid, v in sorted(groups.items()):
        if not syn.get(aid):
            stat["和訳なし"] += 1
            continue
        if aid not in titles:
            stat["dumpに無い"] += 1
            continue
        names = {norm(x) for x in titles[aid]}
        own = [x for x in v if norm(x["title"]) in names]
        if not own:
            stat["本体不明(触らない)"] += 1
            noowner.append((aid, titles[aid][0], v))
            continue
        if len(own) == len(v):
            stat["全頁が本体(触らない)"] += 1
            continue
        stat["遮断した組"] += 1
        for x in v:
            if x in own:
                continue
            block[x["slug"]] = {"aid": aid, "anilist_title": titles[aid][0],
                                "owner": [o["slug"] for o in own], "title": x["title"]}

    old = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    add = sorted(set(block) - set(old))
    rem = sorted(set(old) - set(block))
    print(dict(stat))
    print(f"遮断する頁 {len(block)} (前回 {len(old)} / 新規 +{len(add)} / 外れた -{len(rem)})")
    if apply:
        with open(OUT, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dict(sorted(block.items())), f, ensure_ascii=False, indent=1)
            f.write("\n")
        with open(NOOWN, "w", encoding="utf-8", newline="") as f:
            f.write("aid\tanilist_title\tslug\ttitle\n")
            for aid, at, v in noowner:
                for x in v:
                    f.write(f"{aid}\t{at}\t{x['slug']}\t{x['title']}\n")
        print(f"→ {os.path.relpath(OUT, ROOT)} / {os.path.relpath(NOOWN, ROOT)}")
    else:
        print("(dry-run: --apply で書く)")


if __name__ == "__main__":
    main()
