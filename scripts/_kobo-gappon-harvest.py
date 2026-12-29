#!/usr/bin/env python3
"""合本コーナー①: 楽天Koboの漫画の棚から、題に「合本」と明記された電子書籍を全部集める(2026-12-29 ユーザ裁定で新設)。

合本の定義(ユーザ 2026-12-29)= 「合本」と**明記された物だけ**。愛蔵版・文庫版・1冊にまとめた版は合本ではない(漫画の頁の版)。
「合冊版」は1話ずつの配信のまとめ直しなので集めない。

使い方:
  python scripts/_kobo-gappon-harvest.py           # 全部(約14分・出力は全上書き・途中で止まっても前の控えは残る)
  python scripts/_kobo-gappon-harvest.py --delta   # 新しい物だけ追記(新しい順に60日前まで歩き、その先は2頁続けて既知なら終わり・約15秒)。
                                                   # 週次から呼ぶ = 楽天が返らない日も止めない(前の控えのまま・終わりの番号は0)

楽天は1つの問い合わせで3,000冊まで。超える棚は「新しい順3,000冊+古い順」で両側から取り、子の棚に入らない本は言葉を分けて取る。
紹介文(itemCaption)も捨てずに残す(何巻から何巻までの合本かが書いてある)。間隔は共通の番人(_rate_gate)を通す。
出力: .cache/kobo-gappon-raw.jsonl(git 外・取り直し可)
"""
import argparse
import datetime
import importlib.util
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_s = importlib.util.spec_from_file_location("kc", ROOT / "scripts" / "_kobo-color-harvest.py")
kc = importlib.util.module_from_spec(_s)
_s.loader.exec_module(kc)  # kobo() / genre_children() / TOP を共用(出力の文字コードもここで決まる)

OUT = ROOT / ".cache" / "kobo-gappon-raw.jsonl"
KEEP = kc.KEEP + ("itemCaption",)
# 子の棚に入らず、親の棚に直に在る本(約1,500冊)を取るための言葉。最後の「合本」は残りをすくう窓(両側3,000冊ずつ)
PARENT_WORDS = ("大合本", "超合本版", "新装合本版", "合本版", "合本")


def is_gappon(r):
    return "合本" in unicodedata.normalize("NFKC", f"{r.get('title') or ''}{r.get('seriesName') or ''}")


def add(items, seen, sink):
    n = 0
    for it in items:
        key = it.get("itemNumber") or it.get("itemUrl")
        if not key or key in seen or not is_gappon(it):
            continue
        seen.add(key)
        sink({k: it.get(k) for k in KEEP})
        n += 1
    return n


def walk(word, gid, sort, seen, sink, pages=100):
    """1つの並び順を最後(または3,000冊)まで歩く。返り = (総数, 新しく入った数)"""
    p, total, new = 1, 0, 0
    while p <= pages:
        r = kc.kobo({"title": word, "koboGenreId": gid, "sort": sort, "page": p})
        total = r.get("count") or 0
        items = r.get("Items") or []
        new += add(items, seen, sink)
        if not items or p * 30 >= total:
            break
        p += 1
    return total, new


def both(word, gid, seen, sink):
    """新しい順に3,000冊 → まだ残りが在れば古い順に(重なりを6頁見る)"""
    total, new = walk(word, gid, "-releaseDate", seen, sink)
    if total > 3000:
        new += walk(word, gid, "+releaseDate", seen, sink, min(100, (total - 3000) // 30 + 7))[1]
    return total, new


def full():
    t0, seen, tmp = time.time(), set(), OUT.with_suffix(".jsonl.part")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        def sink(r):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        total = kc.kobo({"title": "合本", "koboGenreId": kc.TOP, "page": 1}).get("count") or 0
        for gid in kc.genre_children(kc.TOP):
            t, n = both("合本", gid, seen, sink)
            f.flush()
            print(f"棚 {gid}: 総数{t} 新しく{n} 累計{len(seen)}/{total} {time.time()-t0:.0f}秒", flush=True)
        for w in PARENT_WORDS:
            if len(seen) >= total:
                break
            t, n = both(w, kc.TOP, seen, sink)
            f.flush()
            print(f"言葉「{w}」: 総数{t} 新しく{n} 累計{len(seen)}/{total} {time.time()-t0:.0f}秒", flush=True)
    # ★半分も取れていない時は前の控えを残す(楽天の不調で空の一覧に置き換えない)
    if len(seen) < total * 0.9:
        print(f"★★ {len(seen)}/{total}冊しか取れなかった → 前の控えは変えない({tmp.name} に残した)")
        return 1
    tmp.replace(OUT)
    print(f"完了: {len(seen)}冊(楽天の総数 {total}) → {OUT} {time.time()-t0:.0f}秒")
    return 0


def day(r):
    m = re.match(r"(\d{4})年(\d\d)月(\d\d)?", r.get("salesDate") or "")
    return "".join(x or "00" for x in m.groups()) if m else ""


def delta():
    if not OUT.exists():
        print("★ 控えが無い → 先に引数なしで全部集める(一覧は前のまま)")
        return 0
    seen = {(r.get("itemNumber") or r.get("itemUrl")) for r in map(json.loads, OUT.open(encoding="utf-8"))}
    # 先頭には前から知っている予約が並ぶ・発売日より後に棚に出る本も在る = 60日前までは既知が続いても歩く
    since = (datetime.date.today() - datetime.timedelta(60)).strftime("%Y%m%d")
    n0, stale, p = len(seen), 0, 1
    with OUT.open("a", encoding="utf-8", newline="\n") as f:
        while p <= 100 and stale < 2:
            try:
                items = kc.kobo({"title": "合本", "koboGenreId": kc.TOP, "sort": "-releaseDate", "page": p}).get("Items") or []
            except Exception as e:
                print(f"★ 楽天が返らない({e.__class__.__name__}) → 前の控え+ここまでの分で進める")
                break
            if not items:
                break
            n = add(items, seen, lambda r: f.write(json.dumps(r, ensure_ascii=False) + "\n"))
            f.flush()
            stale = 0 if n or day(items[-1]) >= since else stale + 1
            p += 1
    print(f"差分完了: 新しく{len(seen)-n0}冊(累計{len(seen)}・{p-1}頁) → {OUT}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--delta", action="store_true", help="新しい物だけ追記")
    sys.exit(delta() if ap.parse_args().delta else full())
