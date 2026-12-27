# -*- coding: utf-8 -*-
"""発売後の書影差し替え追従 (2026-08-25 ユーザ発見: 発売済み30冊中14冊=47%が旧書影)。

型: 楽天は発売前後に画像を更新し、URL末尾の版数が上がる(_1_7.jpg→_1_9.jpg)か
.gif仮書影→実jpgになる。うちは収穫時URLで凍結していた(仮書影検出器は.gif型しか見ない)。

処理: 直近 --days 日以内に発売された巻(ISBN有り)を楽天live再照会し、
現在のURLと異なれば cover-override.jsonl へ追記(ノーマライズ比較・noimage除外)。
★劣化ガード(2026-09-14): live が仮書影(`/{ISBN}.gif` = 著者名と書名を並べただけの画像)で、
  かつ頁に既に書影が在る時は **書かない**。旧実装は「違えば書く」だけで良し悪しを見ず、
  Kobo補完で入れた実書影や実jpgを .gif へ落としていた(885巻の一巡で書込500件中3件)。
  このscriptは週次蒸留が毎回回すので、放置すると毎週潰れ続ける型だった。格上げは従来どおり通る。
→ 対象頁を promote --only-file で再生成(このscriptはリスト出力まで)。
週次蒸留のstep1で --days 45 --ahead-months 1 を回す。

★発売前の巻(2026-10-11 ユーザ裁定 B): 旧実装は「45日前〜今日」に発売された巻しか見ず、
  週次の日より後に出る今月・来月の本は仮書影のまま次の週次まで放置されていた
  (2026-10-08 週次の実測: 10/1〜8発売=322/322が実書影、10/9以降=仮358+無し81がほぼ手つかず)。
  楽天は発売のかなり前に実書影へ差し替える(9/28 のアイドル⑩=差替203冊の75%が発売前・41冊は1か月以上前)。
  --ahead-months N = 今日の翌日〜N か月後の月末に発売予定の巻のうち、**書影が仮(.gif)か無い巻だけ**を足す
  (実書影の巻は発売後に上の窓で追従するので、ここでは引かない=照会数を絞る)。日付が年月だけの予約巻も含む。

★発売前の巻のロゴだけの絵(2026-12-27 ユーザ発見の横展開): 上の「仮」は .gif だけを数えるので、「MFコミックス」
  「Kadokawa Comics A」のようなロゴの .jpg は発売まで残っていた(実測 = 日次の予約収集に本物が在るのに
  ロゴ89・空31・文字だけ9・題字の無い絵など50 = 179巻)。 日次の予約収集のアドレスがページと違う発売前の巻は、
  何か月先でも見る(収集に在る物だけ = 楽天への問い合わせは増えない。 良し悪しは見た目判定が決める)。

★版違いと、45日を過ぎた仮の絵(2026-12-28 同じ報告の横展開): 特装版/限定版を1冊も見ておらず、発売から45日で打ち切り、
  発売日が「年月だけ」の巻も窓に入らなかった → 本物が出ていても仮の絵(.gif)のまま残った(実測27巻)。
  いまは版違いも同じ規則で見る + 発売から1年以内で .gif のままの巻は毎回聞く(本物が出れば外れるので増え続けない)。

usage: python scripts/_cover-release-refresh.py [--days 45] [--ahead-months 0] [--limit 0=無制限] [--plan] [--harvest-only]
       --harvest-only = 日次の予約収集に在る巻だけ見る(楽天には一度も聞かない)
       --plan = 対象の数だけ出して終わる(楽天には問い合わせない)
"""
import argparse
import datetime
import glob
import io
import json
import os
import re
import sys
import time

import yaml
from collections import Counter

_YL = getattr(yaml, "CSafeLoader", yaml.SafeLoader)  # 読み込みが約8倍速い(結果は同じ)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import importlib
_LK = importlib.import_module("_lookup")
_CV = importlib.import_module("_cover_visual")  # ★見た目判定(2026-12-06・アイドル⑩と共有)

# ★仮書影(= 著者名と書名を並べただけの画像)の判定。skill placeholder-cover-refresh と同一規約:
#   本物 = .../{ISBN}_N_N.jpg  /  仮 = .../{ISBN}.gif (サフィックス無し・拡張子gif)
RE_PLACEHOLDER = re.compile(r"/\d{13}\.gif")


def ahead_end(base: datetime.date, months: int) -> datetime.date:
    """base の月から months か月後の月末。"""
    m = base.month - 1 + months
    y, m = base.year + m // 12, m % 12 + 1
    nxt = datetime.date(y + (m == 12), m % 12 + 1, 1)
    return nxt - datetime.timedelta(days=1)


def in_ahead(d: str, hi: str, ahead_hi: str) -> bool:
    """発売日 d が窓の後(hi より後)〜ahead_hi か。予約巻の「年月だけ」の日付も含める。"""
    if len(d) == 10:
        return hi < d <= ahead_hi
    if len(d) == 7 and d[4] == "-":
        return hi[:7] <= d <= ahead_hi[:7]
    return False


def needs_real_cover(cur: str) -> bool:
    """書影が仮(`/{ISBN}.gif`)か、無い/noimage の巻だけ発売前に引き直す。"""
    return (not cur) or bool(RE_PLACEHOLDER.search(cur)) or "noimage" in cur


def load_env():
    env = {}
    for name in (".env.local", ".env"):
        p = os.path.join(ROOT, name)
        if os.path.exists(p):
            for ln in io.open(p, encoding="utf-8"):
                if "=" in ln and not ln.startswith("#"):
                    k, v = ln.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=45)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--from", dest="lo", default=None, help="期間指定 YYYY-MM-DD(--daysより優先。未来も可=予約書影も動く)")
    ap.add_argument("--to", dest="hi", default=None)
    ap.add_argument("--ahead-months", type=int, default=0,
                    help="発売前の巻も見る: 窓の翌日〜Nか月後の月末(0=見ない)。書影が仮/無しの巻だけ")
    ap.add_argument("--plan", action="store_true", help="対象数だけ出して終わる(楽天に問い合わせない)")
    ap.add_argument("--no-harvest", action="store_true", help="日次の予約収集を使わず全部 API で聞く(従来の動き)")
    ap.add_argument("--harvest-only", action="store_true", help="日次の予約収集に在る巻だけ見る(楽天に問い合わせない)")
    ap.add_argument("--dry", action="store_true", help="楽天に聞いて見た目判定まで行うが seed と touched には書かない(確認用)")
    a = ap.parse_args()
    today = datetime.date.today()
    lo = a.lo or (today - datetime.timedelta(days=a.days)).isoformat()
    hi = a.hi or today.isoformat()
    ahead_hi = ahead_end(datetime.date.fromisoformat(hi), a.ahead_months).isoformat() if a.ahead_months > 0 else None
    # ★日次の予約収集を使い回す(2026-12-07): 日次蒸留の _rakuten-preorder-harvest.py は毎朝、同じ楽天Books API の
    #   largeImageUrl を当月〜未来の本について取ってくる。収集が36時間以内なら、そこに在るISBNは問い合わせを省く
    #   (判定の規則は同じ。古い/無い時は全部 API = 従来どおり)。収集に書影が無い本(cover=null)は API で聞き直す。
    harv = {}
    harv_years = set()
    hp = os.path.join(ROOT, ".cache", "preorders", "preorders-latest-full.jsonl")
    if not a.no_harvest and os.path.exists(hp) and time.time() - os.path.getmtime(hp) < 36 * 3600:
        for ln in io.open(hp, encoding="utf-8"):
            try:
                o = json.loads(ln)
            except Exception:
                continue
            if o.get("isbn") and o.get("cover"):
                harv[str(o["isbn"])] = o["cover"]
                harv_years.add(str(o.get("ym") or "")[:4])
    # ★発売ずみなのに仮の絵(.gif)のままの巻は、窓(45日)を過ぎても1年は聞き続ける(2026-12-28)。
    #   旧= 45日で打ち切り+「年月だけ」の発売日は窓に入らない → 本物が出ていても残った(実測27巻・2021〜2026年)。
    late_lo = (datetime.date.fromisoformat(hi) - datetime.timedelta(days=365)).isoformat() if not a.lo else lo
    years = ({lo[:4], hi[:4], late_lo[:4]} | ({ahead_hi[:4]} if ahead_hi else set())
             | {y for y in harv_years if len(y) == 4})

    def moved_ahead(isbn: str, cur: str, d: str) -> bool:
        """発売前の巻で、日次の収集に在る実書影(.gif/noimage 以外)のアドレスがページと違うか。"""
        h = harv.get(isbn) or ""
        return (bool(h) and d[:7] >= hi[:7] and not (len(d) == 10 and d <= hi)
                and h.split("?")[0] != cur.split("?")[0] and "noimage" not in h and not RE_PLACEHOLDER.search(h))

    # 直近発売巻の収集(発売日がlo..hi・ISBN有り) + 発売前で書影が仮/無しの巻(hi<日付<=ahead_hi)
    #   + 発売前で、日次の収集に新しい絵が在る巻(何か月先でも)
    targets = []  # (slug, isbn, cur_cover)
    n_ahead = n_moved = n_late = 0
    seen = set()
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "manga.v2", "*.yml"))):
        t = io.open(f, encoding="utf-8").read()
        if not any(yr in t for yr in years):
            continue
        try:
            y = yaml.load(t, Loader=_YL)
        except Exception:
            continue
        stem = os.path.basename(f)[:-4]
        for ed in y.get("editions") or []:
            # ★版の中の版(versions)と、巻の版違い(特装版/限定版)も同じ規則で見る(2026-12-28: 版違いを1冊も見ておらず、
            #   7〜11月発売の特装版9冊が仮の絵のままだった)。版違いは発売日を持たないので本体の巻の日付を使う。
            items = []
            for h in [ed] + [x for x in ed.get("versions") or [] if isinstance(x, dict)]:
                for v0 in h.get("volumes") or []:
                    items.append((v0, v0.get("release_date")))
                    items += [(x, x.get("release_date") or v0.get("release_date"))
                              for x in v0.get("variants") or [] if isinstance(x, dict)]
            for v, rd in items:
                if not v.get("isbn13"):
                    continue
                isbn = str(v["isbn13"])
                cur = str(v.get("cover_url") or "")
                d = str(rd or "")[:10]
                if len(d) == 10 and lo <= d <= hi:
                    pass
                elif late_lo[:7] <= d[:7] <= hi[:7] and RE_PLACEHOLDER.search(cur) and not (len(d) == 10 and d > hi):
                    n_late += 1
                elif ahead_hi and in_ahead(d, hi, ahead_hi) and needs_real_cover(cur):
                    n_ahead += 1
                elif moved_ahead(isbn, cur, d):
                    n_moved += 1
                else:
                    continue
                if (stem, isbn) in seen:
                    continue
                seen.add((stem, isbn))
                targets.append((stem, isbn, cur))
    print(f"対象巻(発売{lo}〜{hi}): {len(targets) - n_ahead - n_moved - n_late}"
          + f" + 発売から1年以内で仮の絵のまま: {n_late}"
          + (f" + 発売前(〜{ahead_hi}・書影が仮/無し): {n_ahead}" if ahead_hi else "")
          + f" + 発売前(日次の収集に新しい絵): {n_moved}", flush=True)
    if a.harvest_only:
        targets = [t for t in targets if t[1] in harv]
    n_harv_plan = sum(1 for _s, ib, _c in targets if ib in harv)
    print(f"日次の予約収集で済む巻: {n_harv_plan}" + ("" if harv else "(収集が無い/36時間より古い=全部 API)"), flush=True)
    if a.plan:
        print(f"(--plan: 楽天照会 約{(len(targets) - n_harv_plan) * 1.3 / 60:.0f}分の見込み・ここで終了)")
        return
    if a.limit:
        targets = targets[: a.limit]

    # ★見た目判定の画像を先に並べて取り寄せる(1枚ずつ0.5秒あけて取ると、数百巻で数分かかるため)
    _pre = [u for _s, ib, cur in targets if ib in harv and cur and harv[ib].split("?")[0] != cur.split("?")[0]
            and not RE_PLACEHOLDER.search(harv[ib]) for u in (cur, harv[ib])]
    if _pre:
        print(f"見た目判定の画像: {_CV.prefetch(_pre)} 枚を取り寄せた", flush=True)
    env = load_env()
    out = (io.StringIO() if a.dry else
           io.open(os.path.join(ROOT, "data", "seeds", "cover-override.jsonl"), "a", encoding="utf-8", newline="\n"))
    n_vis = Counter()  # ★見た目判定の内訳
    touched = set()
    n_upd = n_same = n_none = n_err = n_down = 0
    n_harv = 0
    for i, (stem, isbn, cur) in enumerate(targets):
        from_harvest = isbn in harv
        if from_harvest:
            live = harv[isbn]
            n_harv += 1
        else:
            try:
                items = _LK.rakuten_live_retry(env, isbn=isbn)
            except Exception:
                n_err += 1
                continue
            live = ""
            for it in items or []:
                d = it.get("Item") or it
                live = d.get("largeImageUrl") or d.get("mediumImageUrl") or ""
                if live:
                    break
        if not live or "noimage" in live:
            n_none += 1
        elif live.split("?")[0] == cur.split("?")[0]:
            n_same += 1
        elif RE_PLACEHOLDER.search(live) and cur:
            # ★劣化ガード(2026-09-14 実測で新設): live が仮書影(= 著者名と書名を並べただけの
            #   `/{ISBN}.gif`)の時は、頁に既に何か書影が在るなら **絶対に書かない**。
            #   旧実装は「頁と違えば書く」だけで良し悪しを見ず、楽天が紙の仮書影を返すISBNで
            #   ①Kobo電子で補完した実書影(jukebox 3巻/吸血バーへようこそ 4巻)
            #   ②実jpg
            #   を .gif へ落としていた(9月発売885巻の一巡で書込500件中3件)。週次蒸留 step1 が
            #   --days 45 で毎回回すため、放置すると Kobo補完/巻抜けfill の書影が毎週潰される。
            #   ★逆方向(仮.gif → 実jpg)と版数上げ(_1_2 → _1_3)は従来どおり通る=格上げは止めない。
            #   ★頁が空(cur無し)の時だけは仮書影でも書く(文字だけでも無いよりは出る)。
            #   ★Kobo由来を一律保護にはしない: 紙の実物が出たらそちらが正しいため
            #   ([[kobo_cover_wrong_for_old_print]] = Kobo電子は注意書き付きの代替)。
            n_down += 1
        else:
            # ★見た目判定(2026-12-06・アイドル⑩と共有 = scripts/_cover_visual.py): URL が変わっても
            #   「同じ絵の上げ直し」「新しいほうがロゴ/文字だけ」は書かない(直近300件の実測 = 同じ絵64件=21%)。
            #   判定できない時(画像を取れない・今は書影なし)は従来どおり書く = 判定の失敗で差し替えを止めない。
            _act, _why = _CV.decide(cur, live)
            n_vis[f"{_act}:{_why}"] += 1
            if _act == "skip":
                if "仮" in _why:
                    n_down += 1
                else:
                    n_same += 1
            else:
                url = live.replace("?_ex=120x120", "?_ex=300x300").replace("?_ex=200x200", "?_ex=300x300")
                out.write(json.dumps({"isbn13": isbn, "cover_url": url, "slug": stem,
                                      "reason": f"発売後差し替え追従(旧:{cur.split('/')[-1][:28]})"
                                                + (f"・{_why}" if _act == "write" else ""),
                                      "at": today.isoformat()}, ensure_ascii=False) + "\n")
                out.flush()
                touched.add(stem)
                n_upd += 1
        if (i + 1) % 200 == 0:
            print(f"  {i + 1}/{len(targets)} 更新{n_upd}", flush=True)
        if not from_harvest:
            time.sleep(1.3)  # 楽天APIの間隔(収集から引いた巻は問い合わせていないので待たない)
    print(f"日次の予約収集から: {n_harv} 巻(楽天への問い合わせを省略)")
    if not a.dry:
        io.open(os.path.join(ROOT, ".cache", "cover-refresh-touched.txt"), "w", encoding="utf-8", newline="\n").write(
            "\n".join(sorted(touched)))
    print("見た目判定: " + (" / ".join(f"{k} {v}" for k, v in n_vis.most_common()) or "なし"))
    print(f"更新{n_upd} / 同一{n_same} / 楽天無し{n_none} / err{n_err} / ★劣化ガードで不採用{n_down} → 対象頁 {len(touched)}")
    if touched:
        print("→ 再生成: python scripts/_promote-bulk-v2.py --only-file .cache/cover-refresh-touched.txt")


if __name__ == "__main__":
    main()
