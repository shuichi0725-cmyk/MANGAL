#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ホームに出さない表紙を、画像を見て決める(2026-12-26 新設)。

ホームの一番上は表紙を大きく1枚見せるので、次の3つは出したくない。 どれも URL では見分けられない。
  p = 「coming soon」やレーベルのロゴだけの仮の絵(発売前の本に多い・URL は普通の jpg)
  k = 肌の色が多い絵(水着など。 まだ札の付いていない新しい作品にある)
  s = 小さい絵(幅300未満。 大きく出すとぼける = 一番上の8冊だけで使う)
  m = 一覧を目で見て外した絵(--ng で足す。 作り直しても残る)

やり方 = 「選ぶ → 画像を見る → だめな物を除いて選び直す」を、だめな物が出なくなるまで繰り返す。
選び方は日付のくじなので、同じデータなら頁を作る時も同じ本になる(= 見た物がそのまま出る)。
画像は楽天の画像配信から取る(API は使わない)。 見た結果は .cache/home-covers.jsonl に残す。

使い方: python scripts/_gen-home-covers.py          → data/home-cover-ng.json を書く
        python scripts/_gen-home-covers.py --sheet  → 見て確かめる一覧(番号つき)を2枚作る
           .cache/home-covers-b.png = 一番上に大きく出る本 / .cache/home-covers-s.png = そのほか(新刊・アニメ・特集・棚・読みたい話)
           ★そのほかが多い時は2枚目から home-covers-s2.png …(1枚 14段まで = 開いた時に番号と絵が見える大きさ。 番号は通し)
        python scripts/_gen-home-covers.py --ng b12,s52 --sheet → 1枚目の12番 と 2枚目の52番 を外して作り直す
        python scripts/_gen-home-covers.py --check out/index.html → 出来上がったホームに、見ていない表紙・外した表紙が無いか(在れば 1)
呼び元 = 週次の手順1(一覧の索引を作った後)・--check は手順3.5(_weekly-postbuild.py)。 読む所 = lib/homeData.ts
"""
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from _cover_visual import analyze_bytes  # noqa: E402  仮の絵の判定は書影の更新と同じ1本

OUT = os.path.join(ROOT, "data", "home-cover-ng.json")
CACHE = os.path.join(ROOT, ".cache", "home-covers.jsonl")
PICK = os.path.join(ROOT, ".cache", "home-picks.json")
NGF = os.path.join(ROOT, ".cache", "home-picks-ng.json")
SMALL_W, SKIN = 300, 0.15
PRE = "https://thumbnail.image.rakuten.co.jp/@0_mall/"


def url(c, size):
    return (c.split("?")[0] if c.startswith("http") else PRE + c) + f"?_ex={size}x{size}"


def skin(im):
    """肌の色の割合(明るい肌だけ。 顔の大写しも数に入る = 迷ったら出さない側)"""
    sm = im.resize((60, 86))
    n = 0
    for (r, g, b), (h, s, v) in zip(list(sm.getdata()), list(sm.convert("HSV").getdata())):
        n += (h <= 23 or h >= 244) and 25 <= s <= 122 and v >= 204 and r > g >= b - 6
    return round(n / (60 * 86), 3)


def logo(im):
    """まわりが真っ白 = ロゴだけの絵(色の付いたロゴは analyze_bytes では仮と出ない)"""
    px = list(im.resize((60, 86)).getdata())
    edge = [px[y * 60 + x] for y in range(86) for x in range(60) if x < 4 or x > 55 or y < 4 or y > 81]
    return sum(min(p) >= 232 for p in edge) >= len(edge) * .97 and sum(min(p) >= 232 for p in px) >= len(px) * .5


def mark(im):
    """絵の指紋(縦横の明るさの変わり目 64個)。 同じロゴの絵は本ごとに URL が違うので、これで見分ける"""
    p = list(im.convert("L").resize((9, 8)).getdata())
    return sum((p[y * 9 + x] > p[y * 9 + x + 1] + 6) << (y * 8 + x) for y in range(8) for x in range(8))


def look(c):
    for i in range(3):
        try:
            req = urllib.request.Request(url(c, 600), headers={"User-Agent": "Mozilla/5.0"})
            data = urllib.request.urlopen(req, timeout=20).read()
            im = Image.open(io.BytesIO(data)).convert("RGB")
            return {"c": c, "w": im.width, "p": analyze_bytes(data)["ph"] or logo(im), "k": skin(im), "h": mark(im)}
        except Exception:
            time.sleep(1 + i)
    return None  # 取れない = 決めない(次の回にまた見る)


def check(html):
    """ホームのHTMLに焼いた本の表紙が、全部 画像を見て通した物か"""
    t = open(html, encoding="utf-8").read()
    big = [b["c"] for d in json.loads(re.search(r'id="ho8d">(.*?)</script>', t, re.S).group(1))["d"] for b in d]
    rsc = "".join(json.loads(x)[1] for x in re.findall(r"self\.__next_f\.push\((\[1,.*?\])\)</script>", t, re.S))
    d = json.JSONDecoder().raw_decode(rsc, rsc.index('{"base":"'))[0]
    rows = d["news"] + d["anime"] + [x for x in d["feature"] if x] + d["weekend"] + d["words"]
    small = [b[2] for r in rows for b in r["b"]] + [x["c"] for x in d["birthday"] if x] + [x[0] for x in d["shelf"].values() if x[0]]
    seen = {json.loads(ln)["c"] for ln in open(CACHE, encoding="utf-8")}
    ng = json.load(open(OUT, encoding="utf-8"))
    bad = [c for c in big + small if ng.get(c, "s") != "s"] + [c for c in big if ng.get(c) == "s"]
    new = sorted(set(big + small) - seen)
    print(f"ホーム({d['base']} から14日)の表紙 {len(set(big + small))}枚: 見ていない {len(new)}・外したはず {len(bad)} {(new + bad)[:5]}")
    if new or bad:
        print("  → python scripts/_gen-home-covers.py --sheet で見直し、ビルドし直す(1〜2枚なら、次の週次まで待ってもよい)")
    return 1 if new or bad else 0


def main():
    if "--check" in sys.argv:
        sys.exit(check(sys.argv[sys.argv.index("--check") + 1]))
    seen = {}
    if os.path.exists(CACHE):
        for ln in open(CACHE, encoding="utf-8"):
            o = json.loads(ln)
            if "h" in o:
                seen[o["c"]] = o
    ng = {c: v for c, v in json.load(open(OUT, encoding="utf-8")).items() if v == "m"} if os.path.exists(OUT) else {}
    if "--ng" in sys.argv:
        last = json.load(open(PICK, encoding="utf-8"))
        for x in sys.argv[sys.argv.index("--ng") + 1].split(","):
            ng[last[{"b": "big", "s": "small"}[x[0]]][int(x[1:]) - 1]] = "m"
    for turn in range(1, 13):
        json.dump(ng, open(NGF, "w", encoding="utf-8"))
        r = subprocess.run(["npx", "tsx", os.path.join("scripts", "home-picks.ts"), NGF, PICK], cwd=ROOT, shell=os.name == "nt", capture_output=True, text=True, encoding="utf-8")
        if r.returncode:
            sys.exit(r.stderr[-3000:])
        pick = json.load(open(PICK, encoding="utf-8"))
        big = set(pick["big"])
        want = sorted(big | set(pick["small"]))
        new = [c for c in sorted(set(want) | set(ng)) if c not in seen]  # 外した絵も見ておく = 同じ絵を別の本で見分けるため
        with ThreadPoolExecutor(6) as ex, open(CACHE, "a", encoding="utf-8", newline="\n") as f:
            for r in ex.map(look, new):
                if r:
                    seen[r["c"]] = r
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
        add = {}
        # 一度外した仮の絵・目で外した絵と同じ絵なら、別の本でも外す(ほとんど無地の絵は比べない)
        bad = [seen[c]["h"] for c, v in ng.items() if v in "pm" and c in seen and bin(seen[c]["h"]).count("1") >= 6]
        for c in want:
            r = seen.get(c)
            if not r:
                continue
            why = "p" if r["p"] or any(bin(r["h"] ^ h).count("1") <= 3 for h in bad) else "k" if r["k"] >= SKIN else "s" if c in big and r["w"] < SMALL_W else None
            if why and c not in ng:
                add[c] = why
        print(f"{turn}回目: 表紙 {len(want)}枚・新しく見た {len(new)}・除く {len(add)}", flush=True)
        ng.update(add)
        if not add:
            break
    miss = sum(1 for c in want if c not in seen)
    less = [n for d in pick["days"] for n in d if n < 8]
    if less:
        print(f"★一番上の本が8冊そろわない日が在る: {pick['days']}(紹介文・表紙・アニメと新刊のデータを確かめる)")
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(dict(sorted(ng.items())), f, ensure_ascii=False, indent=0)
        f.write("\n")
    n = {k: sum(1 for v in ng.values() if v == k) for k in "pksm"}
    print(f"書いた: {os.path.relpath(OUT, ROOT)} {len(ng)}件(仮の絵 {n['p']}・肌 {n['k']}・小さい {n['s']}・目で見て {n['m']})/ 見られなかった表紙 {miss}")
    if "--sheet" in sys.argv:
        sheet(pick["big"], 12, 150, "home-covers-b.png")
        sheet(pick["small"], 22, 100, "home-covers-s.png")


def sheet(allc, cols, w, name):
    for p in range(1, 10):          # 前の回の2枚目からを残さない(枚数が減った時に、古い一覧を見てしまう)
        old = os.path.join(ROOT, ".cache", name.replace(".png", f"{p + 1}.png"))
        if os.path.exists(old):
            os.remove(old)
    for p, at in enumerate(range(0, len(allc), cols * 14)):
        page(allc[at:at + cols * 14], at, cols, w, name.replace(".png", f"{p + 1}.png") if p else name)


def page(covers, at, cols, w, name):
    h = int(w * 1.43)
    o = Image.new("RGB", (cols * (w + 6), -(-len(covers) // cols) * (h + 6)), "#333")
    dr = ImageDraw.Draw(o)

    def get(c):
        try:
            req = urllib.request.Request(url(c, 300), headers={"User-Agent": "Mozilla/5.0"})
            return Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=20).read())).convert("RGB").resize((w, h))
        except Exception:
            return None

    with ThreadPoolExecutor(6) as ex:
        for i, im in enumerate(ex.map(get, covers)):
            x, y = i % cols * (w + 6), i // cols * (h + 6)
            if im:
                o.paste(im, (x, y))
            dr.rectangle([x, y, x + 24, y + 12], fill="#000")
            dr.text((x + 3, y + 1), str(at + i + 1), fill="#d8f838")
    o.save(os.path.join(ROOT, ".cache", name))
    print(f"一覧: .cache/{name}({at + 1}〜{at + len(covers)}番)")


if __name__ == "__main__":
    main()
