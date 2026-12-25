#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""実験環境(exp/**)だけ: 抜粋(約1,400作)の索引を、本番の全件の索引に差し替える(2026-12-25)。

作者の年表・雑誌と年の本棚・検索などは「全作品が揃っている」ことが見た目そのものなので、
抜粋のままだと棚がほとんど空で、出来を確かめられない。 作品頁は抜粋のまま(= ビルドの時間と枚数は増やさない)。
抜粋にだけ在る作品(前回の週次より後に足した物)は、うしろに足して残す。
★前回の週次より後に slug を付け直した作品は、本番の索引に古い slug で入っている。 そのまま足すと同じ作品が
  2つ並ぶ(2026-12-26 魔法少女の棚のセーラームーン)ので、転送表で新しい slug に読み替えて1つにする。

使い方: python3 scripts/_exp-full-index.py <本番の索引を取った場所> <.preview-data>
呼び元 = .github/workflows/deploy-preview.yml(本番の配信・週次・テスト環境では使わない)
"""
import json
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(p, d):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))


def aliases():
    """古い slug → いまの slug(転送表の正本。 1行1組の平らな yml なので自前で読む = CI に yaml を足さない)"""
    m = {}
    p = os.path.join(HERE, "..", "data", "slug-aliases.yml")
    if os.path.exists(p):
        for ln in open(p, encoding="utf-8"):
            a, sep, b = ln.partition(": ")
            if sep and not ln.startswith(("#", " ")):
                m[a.strip().strip("'\"")] = b.strip().strip("'\"")
    return m


def main(src, dst):
    full = load(os.path.join(src, "manga-list-index.json"))
    part = load(os.path.join(dst, "manga-list-index.json"))
    at = full["f"].index("slug")
    al = aliases()

    def now(s):
        for _ in range(9):                 # 転送の転送もたどる(輪になっていても止まる)
            if s not in al or al[s] == s:
                break
            s = al[s]
        return s
    # 抜粋に在る作品は抜粋の行(いちばん新しい中身)を、本番に古い slug で在る行の場所に置く
    fresh = {r[at]: r for r in part["d"]} if part["f"] == full["f"] else {}
    rows, have = [], set()
    for r in full["d"]:
        s = now(r[at])
        if s in have:
            continue
        have.add(s)
        if s in fresh:
            r = fresh[s]
        elif s != r[at]:
            r = r[:at] + [s] + r[at + 1:]
        rows.append(r)
    moved = len(full["d"]) - len(rows)
    full["d"] = rows
    # 列の並びが同じ時だけ足せる(列が増えた直後は本番の側だけで見せる)
    more = [r for r in part["d"] if r[at] not in have] if part["f"] == full["f"] else []
    full["d"] += more
    save(os.path.join(dst, "manga-list-index.json"), full)
    for name in ("manga-catch-index.json", "manga-alt-index.json"):
        p = os.path.join(src, name)
        if os.path.exists(p):
            save(os.path.join(dst, name), {**{now(k): v for k, v in load(p).items()}, **load(os.path.join(dst, name))})
    head = load(os.path.join(src, "manga-list-head.json"))
    hat = head["f"].index("slug")
    head["d"] = [r[:hat] + [now(r[hat])] + r[hat + 1:] for r in head["d"]]
    save(os.path.join(dst, "manga-list-head.json"), head)
    # 索引から作る物(列形式・紹介文の並び版・題名索引の頁割り)
    subprocess.run([sys.executable, os.path.join(HERE, "_index_files.py"), "build", dst], check=True)
    subprocess.run([sys.executable, os.path.join(HERE, "_gen-titles-pages.py")], check=True)
    print(f"実験環境の索引 = {len(full['d'])}作(うち抜粋にだけ在る物 {len(more)}作・同じ作品なので1つにした行 {moved})")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
