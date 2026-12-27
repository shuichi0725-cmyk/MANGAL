#!/usr/bin/env python3
"""作者の頁のアドレスの台帳 = data/seeds/author-keys.json(作者の名前 → /author/ の後ろ)。2026-12-27 新設。

なぜ要るか: サイトは作者の頁のアドレスを「よみ → ローマ字」から毎回作り、同じよみの人には並び順で -2, -3… を付ける(lib/authors.ts)。
  だから **よみを直す・同じよみの人が増える・作品の並びが変わる** と、公開済みの作者の頁のアドレスが動く。
  2026-12-27 に作者のよみを一括で直した時は 473人ぶんが動き、71人ぶんは「同じアドレスに別の人」が入る所だった。
  公開済みのアドレスは変えない(2026-12-24 ユーザ裁定)に合わせ、最初の公開時のアドレスをこの台帳で固定する。
しくみ: サイトは頁の authors[].romaji からアドレスを作る。 promote が書き出す直前に apply() がこの台帳の値を romaji に入れる
  (よみから作った物と同じなら触らない)= **サイトのコードは変えていない**。
規則: 台帳に在る人 = その値のまま。 無い人 = よみから作った物。 同じ物か「同じ物-数字」が台帳に在れば、次の番号。
★足すだけ(消さない・変えない)。 名前の字を直した人は新しい人として入る。

  python scripts/_author_keys.py                                   # 読むだけ: 台帳に無い人 / 頁の値が台帳と違う頁 / 重なり
  python scripts/_author_keys.py --add [--out <stem の一覧>]        # 週次 step1: 新しい人を台帳へ足し、作り直す頁の一覧を書く
"""
from __future__ import annotations
import argparse
import collections
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = ROOT / "data" / "seeds" / "author-keys.json"
MV2 = ROOT / "data" / "manga.v2"
_reg: dict[str, str] | None = None
_grp: dict[str, int] = {}


def slug(s: str) -> str:
    """lib/authorKey.ts の slugifyRomaji と同じ。"""
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")


def _note(key: str) -> None:
    """key が使う番号を覚える(foo → foo:1 / foo-3 → foo:3 と foo-3:1)。"""
    _grp[key] = max(_grp.get(key, 0), 1)
    m = re.fullmatch(r"(.+)-(\d{1,2})", key)
    if m:
        _grp[m[1]] = max(_grp.get(m[1], 0), int(m[2]))


def load() -> dict[str, str]:
    global _reg
    if _reg is None:
        _reg = json.loads(REG.read_text(encoding="utf-8")) if REG.exists() else {}
        _grp.clear()
        for k in _reg.values():
            _note(k)
    return _reg


def key_for(name: str, romaji: str) -> str:
    """その人のアドレス。 romaji = よみから作ったローマ字。 作れない人は ""。"""
    reg = load()
    if name in reg:
        return reg[name]
    nat = slug(romaji)
    if not nat:
        return ""
    n = _grp.get(nat, 0)
    return nat if n == 0 else f"{nat}-{n + 1}"


def apply(doc: dict, romanize) -> bool:
    """頁の作者ぜんぶの romaji を台帳に合わせる(よみの在る人だけ)。 変わったら True。"""
    ch = False
    for k in ("authors", "original_authors"):
        for a in doc.get(k) or []:
            if not isinstance(a, dict) or not a.get("kana"):
                continue
            rom = romanize(a["kana"])
            key = key_for((a.get("name") or "").strip(), rom)
            want = rom if slug(rom) == key else key
            if want and a.get("romaji") != want:
                a["romaji"] = want
                ch = True
    return ch


def _read(fn: str):
    import yaml
    s = (MV2 / fn).read_text(encoding="utf-8")
    out, nokana = [], []
    for m in re.finditer(r"^(?:original_)?authors:\n((?:[- ].*\n)+)", s, re.M):
        for a in yaml.load("x:\n" + m[1], Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))["x"] or []:
            if isinstance(a, dict) and a.get("name") and a.get("kana"):
                out.append((str(a["name"]).strip(), str(a.get("romaji") or "")))
            elif isinstance(a, dict) and a.get("name"):
                nokana.append(str(a["name"]).strip())
    return fn[:-4], out, nokana


def twins(new: set, known: set) -> list:
    """新しい名前のうち、台帳の誰かと「書かれ方だけ」が違う物(同じ人なら作者の頁が2つに割れる・片方の作品が並ばない)。"""
    from _kana_rules import name_key
    at = collections.defaultdict(list)
    for n in known:
        at[name_key(n)].append(n)
    return sorted((n, sorted(x for x in at[name_key(n)] if x != n)) for n in new if name_key(n) and any(x != n for x in at[name_key(n)]))


def scan():
    fs = sorted(f for f in os.listdir(MV2) if f.endswith(".yml"))
    with ProcessPoolExecutor(min(12, os.cpu_count() or 4)) as ex:
        return list(ex.map(_read, fs, chunksize=300))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--add", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    reg = load()
    pages = scan()
    new: dict[str, str] = {}
    for _, au, _ in pages:                    # 頁の名前順 = いつ回しても同じ順
        for nm, rom in au:
            if nm not in reg and nm not in new and slug(rom):
                k = slug(rom)
                if _grp.get(k, 0):            # 頁を作った後に同じよみの人が増えた → 次の番号
                    k = key_for(nm, rom)
                new[nm] = k
                _note(k)
    al = {**reg, **new}
    dup = [k for k, n in collections.Counter(al.values()).items() if n > 1]
    bad = sorted({st for st, au, _ in pages for nm, rom in au if nm in al and slug(rom) != al[nm]})
    norom = sorted({nm for _, au, _ in pages for nm, rom in au if not slug(rom) and nm not in al})
    print(f"台帳 {len(reg)} 人 / 台帳に無い人 {len(new)} / 頁の値が台帳と違う頁 {len(bad)} / アドレスの重なり {len(dup)} / よみからローマ字を作れない人 {len(norom)}")
    if norom:
        print("  作れない人の例:", "、".join(norom[:8]))
    if dup:
        print("  ★重なり:", dup[:10])
        return 1
    # ★新しい人・よみの無い人が、前から居る人と書かれ方だけ違わないか(2026-12-27: 「さいとうプロ」と「さいとう・プロ」型 46組)
    tw = twins(set(new) | {n for _, _, nk in pages for n in nk if n not in reg}, set(reg) | set(new))
    if tw:
        print(f"  ★書かれ方だけ違う人 {len(tw)}(同じ人なら data/seeds/author-name-variants.tsv に1行。 別の人ならそのまま):")
        for n, xs in tw[:20]:
            print(f"     {n} ↔ {'、'.join(xs)}")
    if a.add and new:
        REG.write_text(json.dumps(dict(sorted(al.items())), ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
        print(f"  台帳へ {len(new)} 人を足した")
    if a.out:
        Path(a.out).write_text("".join(s + "\n" for s in bad), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
