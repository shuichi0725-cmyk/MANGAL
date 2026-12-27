"""書影の「見た目判定」(2026-12-06 新設・調査 = 記憶 cover_visual_judge_survey)。

URL の形(`/{ISBN}.gif` か `_1_N.jpg` か)では
  ・ロゴだけ/文字だけの jpg(「DC NEXT coming soon」「B's-LOG COMICS」等。URLは普通の jpg)
  ・同じ絵の版数上げ(`_1_29.jpg` → `_1_31.jpg`。直近300件の21%)
が見分けられない。画像そのものを見て決める。週次 `_cover-release-refresh.py` と
アイドル運転⑩ `_placeholder-cover-refresh.py` の**両方がこの1本を使う**(判定の二重実装をしない)。

判定(300件の実測で決めた・境界は記憶に):
  仮(文字だけ・ロゴ) = 120x180 縮小・RGB上位3bit量子化で
      上位2色の割合 >= 0.78 かつ 彩度(max-min>40)の画素 <= 10% かつ 最多色が明るい(各成分>=5/7)
      (暗い単色背景の実書影 = 最多色が黒 → 実)
  同じ絵 = 16x16 dHash のハミング距離 <= 8(迷う距離は「違う絵」= 書く側に倒す)

画像は楽天の画像配信(thumbnail.image.rakuten.co.jp)から取る = API の問い合わせ回数は増えない。
判定結果は URL ごとに `.cache/cover-visual/verdicts.jsonl` に残す(同じ画像を二度取りに行かない)。
取れなかった時は None = 呼び出し側は**従来の動き**に戻す(判定できないことで差し替えを止めない)。
"""
from __future__ import annotations

import io
import json
import os
import re
import time
import urllib.request
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache", "cover-visual", "verdicts.jsonl")
SAME_HAM = 8
FETCH_GAP = 0.5  # 画像配信への間隔(秒)。キャッシュ命中時は待たない

_verdicts: dict | None = None
_last_fetch = 0.0


def _key(url: str) -> str:
    return re.sub(r"\?.*$", "", url or "")


def _load() -> dict:
    global _verdicts
    if _verdicts is None:
        _verdicts = {}
        if os.path.exists(CACHE):
            for ln in io.open(CACHE, encoding="utf-8"):
                try:
                    o = json.loads(ln)
                    _verdicts[o["u"]] = o
                except Exception:
                    pass
    return _verdicts


def analyze_bytes(data: bytes) -> dict:
    """画像バイト列 → {"ph": 仮か, "dh": dHash(int), "top2": 上位2色割合, "sat": 彩度画素割合}"""
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert("RGB")
    sm = im.copy()
    sm.thumbnail((120, 180))
    px = list(sm.getdata())
    n = max(len(px), 1)
    q = Counter((r >> 5, g >> 5, b >> 5) for r, g, b in px)
    mc = q.most_common(2)
    top2 = (mc[0][1] + (mc[1][1] if len(mc) > 1 else 0)) / n
    sat = sum(1 for r, g, b in px if max(r, g, b) - min(r, g, b) > 40) / n
    light = min(mc[0][0]) >= 5
    g = im.convert("L").resize((17, 16), Image.LANCZOS)
    a = list(g.getdata())
    h = 0
    for y in range(16):
        for x in range(16):
            h = (h << 1) | (a[y * 17 + x] > a[y * 17 + x + 1])
    return {"ph": bool(top2 >= 0.78 and sat <= 0.10 and light), "dh": h,
            "top2": round(top2, 3), "sat": round(sat, 3)}


def judge(url: str) -> dict | None:
    """URL の書影を判定(キャッシュ優先)。取れない/壊れている時は None。"""
    global _last_fetch
    k = _key(url)
    if not k:
        return None
    v = _load()
    if k in v:
        return v[k]
    wait = FETCH_GAP - (time.time() - _last_fetch)
    if wait > 0:
        time.sleep(wait)
    try:
        req = urllib.request.Request(k + "?_ex=300x300", headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(req, timeout=20).read()
        _last_fetch = time.time()
        r = analyze_bytes(data)
    except Exception:
        _last_fetch = time.time()
        return None
    r = {"u": k, **r, "at": time.strftime("%Y-%m-%d")}
    v[k] = r
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    with io.open(CACHE, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return r


def prefetch(urls, workers: int = 6) -> int:
    """まだ判定していない画像を並べて取り寄せ、台帳に足す(1枚ずつ judge() を呼ぶ前の下ごしらえ)。 戻り値 = 足した枚数。
    取れなかった物は台帳に書かない = あとの judge() がもう一度取りに行く。 本数は _gen-home-covers.py と同じ6本。"""
    from concurrent.futures import ThreadPoolExecutor
    v = _load()
    todo = [k for k in dict.fromkeys(_key(u) for u in urls) if k.startswith("http") and k not in v]

    def one(k):
        try:
            req = urllib.request.Request(k + "?_ex=300x300", headers={"User-Agent": "Mozilla/5.0"})
            return {"u": k, **analyze_bytes(urllib.request.urlopen(req, timeout=20).read()), "at": time.strftime("%Y-%m-%d")}
        except Exception:
            return None
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    n = 0
    with ThreadPoolExecutor(workers) as ex, io.open(CACHE, "a", encoding="utf-8", newline="\n") as f:
        for r in ex.map(one, todo):
            if r:
                v[r["u"]] = r
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
                n += 1
    return n


def same_picture(a: dict, b: dict) -> bool:
    return bin(int(a["dh"]) ^ int(b["dh"])).count("1") <= SAME_HAM


def decide(cur: str, new: str) -> tuple[str, str]:
    """今の書影 cur → 楽天の書影 new を書くか。戻り値 (action, 理由)。
    action = "write" / "skip" / "unknown"(判定できない = 呼び出し側は従来の動き)。
    ★頁に書影が無い時は判定しない(仮でも無いよりは出す = 従来規則)。"""
    if not cur or "noimage" in cur:
        return "unknown", "今は書影なし"
    jn = judge(new)
    jc = judge(cur)
    if jn is None or jc is None:
        return "unknown", "画像を取れない"
    if jn["ph"] and not jc["ph"]:
        return "skip", "新しいほうが仮(文字だけ・ロゴ)=劣化"
    if jn["ph"] and jc["ph"]:
        return "skip", "どちらも仮(文字だけ・ロゴ)"
    if jc["ph"]:
        return "write", "仮→実(見た目)"
    if same_picture(jc, jn):
        return "skip", "同じ絵の上げ直し"
    return "write", "違う絵(帯・表紙替え等)"
