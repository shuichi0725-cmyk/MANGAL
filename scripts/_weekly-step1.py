# -*- coding: utf-8 -*-
"""週次蒸留 手順1 = 事前再生成のオーケストレータ (2026-08-26 新設)。

★背景: 生成器13本がskillの散文リストで、新機能のたび人手追記=追記漏れがそのまま
恒久stale化する構造だった(shinkan/anilist-status-map等、日付入り★追記が並ぶのが症状)。
このscriptのSTEPSが**唯一の正本**。新しい生成器を足す時はここに足す(skillには足さない)。

  python scripts/_weekly-step1.py                 # 全step順次実行(失敗で即exit 1)
  python scripts/_weekly-step1.py --from shinkan  # 途中から再開
  python scripts/_weekly-step1.py --skip tameshiyomi-harvest,tameshiyomi-expand  # 明示skip
  python scripts/_weekly-step1.py --list          # 計画表示のみ

特殊step:
  - calendar-prod/preview: <当月YYYY-MM> はJSTで自動導出
  - cover-refresh: 終了後 .cache/cover-refresh-touched.txt が非空なら
    promote --only-file を自動連鎖(差し替え書影を頁へ反映してから索引を焼く)
  - cover-unreflected: 終了後 .cache/cover-unreflected-slugs.txt が非空なら同じく promote を自動連鎖
  - completion-released: 承認済みの完結候補のうち最終巻が発売された分を適用 → 非空なら promote を自動連鎖
  - demographic-worklist: 対象読者の確かさAを seed realign へ自動追記 → 非空なら promote を自動連鎖(2026-12-15)
"""
from __future__ import annotations
import argparse
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
YM = datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m")

# (name, argv, 説明)。順序=依存順(カレンダー→書影refresh→shinkan、索引は最後)。
STEPS = [
    ("animatetimes-weekly", ["_animatetimes-season-crawl.py", "--weekly"],
     "アニメイトタイムズ季節まとめの差分チェック(最新2季+次季探索→gap TSV更新。fail-soft=網断でも続行)"),
    ("anime-season-refresh", ["_anime-season-harvest.py", "--latest", "--refresh"],
     "AniList当季+次2季の再収穫(季単位置換・成功時のみ。旧=7/12凍結でコーナーが増えなかった)"),
    ("anime-season-join",  ["_anime-season-join.py", "--rebuild-map"],
     "アニメ季節→頁join(★マップ必ず再構築=stale事故の型対策)"),
    # ★2026-09-14: カレンダーUI(ホームのCalendarView/TimeMachine)を撤去したため、
    #   data/calendar は**配信しない内部中間物**になった(out/calendar の overlay も廃止)。
    #   生成自体は残す = 次の shinkan ステップ(_gen-shinkan-data.py)の入力だから。
    #   preview暦(public/calendar)は読み手が消えたので廃止。
    ("calendar-prod",     ["_build-calendar.py", "data/manga.v2", "data/calendar", YM],
     "本番フルカレンダー(=/shinkan データ生成の入力。配信はしない)"),
    # ★2026-10-11 ユーザ裁定 B: 発売前の巻(〜来月末)も、書影が仮(.gif)か無い巻だけ引き直す
    #   (旧=今日までに発売した巻だけ=週次の日より後に出る今月の本は仮書影のまま次の週次まで残った)。
    ("cover-refresh",     ["_cover-release-refresh.py", "--days", "45", "--ahead-months", "1"],
     "書影差し替え追従: 発売後45日+発売前〜来月末の仮/無し(~65分=約2,500巻。touched非空→promote自動連鎖)"),
    # ★2026-11-15 週次で結線: アイドル運転⑩(placeholder-cover-refresh)が cover-override.jsonl に足した書影は
    #   頁再生成が挟まらず、旧=skillの散文手順(算出→promote)を人が索引の前に挟む約束だった。11/15 は索引の後に
    #   気づいて索引3本+導出4本を焼き直した(16頁)。shinkan と索引は頁の書影を焼き込むので、その前に機械で反映する。
    ("cover-unreflected", ["_cover-override-unreflected.py", "--out", ".cache/cover-unreflected-slugs.txt"],
     "cover-override seed にあって頁に無い書影の算出(~10秒。非空→promote自動連鎖。shinkan・索引より前)"),
    # ★2026-11-18 ユーザ裁定「発売後に適用・週次で自動」: 「完結適用して」で Opus+ が再判定し、最終巻が発売前だった行に
    #   「承認済み」の印を付けておく(_completion-judge.py --approve)。 毎週ここで発売日を過ぎた分だけ status-corrections へ入れ、
    #   頁を再生成してから shinkan・索引を焼く(未承認の行=再判定待ちは触らない)。
    ("completion-released", ["_completion-judge.py", "--apply-released", "--out", ".cache/completion/released-touched.txt"],
     "完結: 承認済みで最終巻が発売された行を適用(~数秒。非空→promote自動連鎖。shinkan・索引より前)"),
    # ★2026-12-27 総点検の根っこの直し: 予約から作る頁は原作と絵の区別が無く全員「作・画」で生まれ、直す決まった工程が無かった
    #   (12/27 に一括で 2,584頁を是正)。国会図書館の手元データに本が入った頁から、毎週ここで直る(外へは聞かない・300頁超は書かない)。
    ("author-roles",      ["_ndl-author-roles.py", "auto", "--out", ".cache/author-roles-stems.txt"],
     "作者の役(原作/作画)を国会図書館の手元データで直す(~25秒。非空→promote自動連鎖。shinkan・索引より前)"),
    ("shinkan",           ["_gen-shinkan-data.py"],
     "/shinkan 月別データ(カレンダー・書影refreshの後)"),
    ("corner-stocks",     ["_gen-corner-stocks.py"], "三世代/featured stock"),
    ("daily-feature",     ["_gen-daily-feature.py"], "日替わり特集stock補充(既存日は凍結)"),
    ("corner-auto",       ["_gen-corner-auto.py"], "周年/豪華版 JSON(66k走査 ~5分)"),
    ("tameshiyomi-harvest", ["_tameshiyomi-harvest.py", "--limit", "100"],
     "試し読み新規アンカー発見(TinyFish ~100検索)"),
    ("tameshiyomi-expand", ["_tameshiyomi-harvest.py", "--expand", "--expand-limit", "300"],
     "新規アンカーの全巻展開(残はアイドル運転が消化)"),
    ("tameshiyomi-map",   ["_gen-tameshiyomi-map.py"], "試し読みマップ(blmax反映 ~2秒)"),
    ("tameshiyomi-ln",    ["_audit-tameshiyomi-ln.py"],
     "LN混入検査(領民0人型。flag増=誤アンカー→差替)"),
    ("anilist-status",    ["_gen-anilist-status-map.py"],
     "AniList statusマップ(連載中→完結降格の鮮度維持)"),
    ("placeholder-queue", ["_placeholder-cover-refresh.py", "--build-queue"],
     "書影queue週次再算出(消化=アイドル運転⑩)"),
    # ★2026-10-22: 作品頁の「著者: Wikidata」リンクを、頁の著者/原作者と一致しないQIDの頁で隠す一覧(data/author-qid-hide.json)。
    #   per-case の著者是正で一致/不一致が動くので週次で焼き直す(外部へは出ない・手元の作家表/AniList dump/種2のみ)。
    ("author-qid-hide",   ["_audit-author-qid.py"],
     "著者QID不一致の頁一覧(著者: Wikidata リンクの非表示用)+監査TSV"),
    # ★2026-11-27 ユーザ裁定「たして」: 対象読者の調査一覧を毎週作り直す(読み取り専用・本番には書かない)。
    #   連載誌の根拠台帳を先に焼き直す(一覧の「連載誌の裏付け」の入力)。確かさAの新規が出たら週次の報告で件数を言い、
    #   適用は「反映して」のGOの後(seed realign へ追記 → reflect)。日次で作った新頁もここで自動的に一覧に載る。
    ("magazine-ledger",   ["_magazine-ledger.py", "build"],
     "連載誌の根拠台帳の表を焼き直す(~20秒・読み取り専用)"),
    ("demographic-worklist", ["_demographic-worklist.py", "--seed-a", "--auto"],
     "対象読者の調査一覧+確かさA/B(~1分)。★確かさAは seed realign へ自動追記→非空なら promote 自動連鎖(2026-12-15 ユーザ裁定・300頁超は書かない)"),
    # ★2026-12-27: 作者の頁のアドレスの台帳(data/seeds/author-keys.json)。よみを直す・同じよみの人が増えると、公開済みの
    #   アドレスが動く作りだったので、台帳で固定した。新しい人をここで足す(足し忘れると同じよみの2人が次の週に入れ替わり得る)。
    ("author-keys",       ["_author_keys.py", "--add", "--out", ".cache/author-keys-stems.txt"],
     "作者の頁のアドレスの台帳へ新しい人を足す(~7秒。非空→promote自動連鎖。★頁を変える工程の最後・索引より前)"),
    ("masters-json",      ["gen-masters-json.ts"],
     "左レール用マスタJSON(publishers+magazines 48.6KB を全頁RSCから外す受け皿。★2026-09-09新設)"),
    ("list-index",        ["_build-list-index.py", "data/manga.v2", "data"],
     "本番索引(~10分。★生成物stepの最後=上の変更を焼き込む。索引から導出するstepだけこの後)"),
    ("vol-covers",        ["_build-vol-covers.py", "data/manga.v2", "data"],
     "本棚の巻の書影索引 data/vc/ 64本(~1分・2026-10-31 本棚の本番化。r2-sync/差分反映が配る。★list-index と同じく頁の最終形から作る)"),
    ("titles-pages",      ["_gen-titles-pages.py"],
     "題名索引ハブJSON(/titles 50音×200件頁+sitemapの単一ソース。★索引から導出=list-indexの後)"),
    ("anime-season-view", ["_build-anime-season-view.py"],
     "/anime 季節ビューJSON(links+索引→anime-seasons-view.json。★索引から導出=list-indexの後。旧=未配線で凍結)"),
    # ★2026-11-14 ユーザ依頼「隠し要素の作り直しを週次に結線する」: 旧 = 手動(要素の見直しが進んでも羅針盤に届かなかった)。
    #   入力 = 本番索引の themes + AniList dump + data/seeds/element-hidden.json + anilist-related-tags.json(関連作の引き継ぎ)。
    ("compass-hidden",    ["_build-compass-hidden.py"],
     "羅針盤の隠し要素 public/data/compass-hidden.v1.json(~15秒・モデル不使用。★索引から導出=list-indexの後)"),
    # ★2026-12-08 ユーザ依頼「カラー版を週次で自動で増やしたい」: 旧 = 8/13 以降 build 未実行で、アイドル⑪の収集が本番に届かなかった。
    #   入力 = .cache/kobo-color-raw.jsonl(⑪)+ 本番索引(manga-list-index/alt-index)。出力 = public/data/color-editions.json(一覧/ホームのコーナー)
    #   + data/seeds/color-editions.yml + unmatched TSV。★頁のカラー版帯(ColorEditionNote)はマウント除去のまま=頁表示は増えない。
    ("color-editions",    ["_color-editions-build.py"],
     "カラー版一覧/ホームのコーナー(アイドル⑪の収集を本番頁と照合 ~数秒・★索引から導出=list-indexの後)"),
    # ★2026-12-29 新設: 合本のコーナー(/gappon)。楽天Koboの新着だけ足す(返らない日は前の控えのまま)→ 作品の頁と結び直す。
    #   結べない題・紙の「合本」= data/seeds/gappon-rulings.yml / 判定の一覧 = docs/production-diagnostics/gappon-review.tsv
    ("gappon-harvest",    ["_kobo-gappon-harvest.py", "--delta"],
     "合本の新着を楽天Koboから足す(~15秒・失敗しても続ける)"),
    ("gappon-editions",   ["_gappon-build.py", "--kindle"],
     "合本の一覧 public/data/gappon-editions.json(~50秒・Kindle の番号は手元の控えから・★索引から導出=list-indexの後)"),
    # ★2026-12-25: 旧 = 手で回した時だけ(7月から未実行)。その間の統合・改名・新しい頁が届かず、行き先の無いリンク4冊と、
    #   頁が在るのに「作品のページはありません」と出る巻が114冊あった。索引と ISBN索引(古ければ自動で作り直す)から引き直す。
    ("zenshuu-view",      ["_gen-zenshuu-data.py"],
     "全集10種の一覧の行き先(~1分・外部へは出ない。★索引から導出=list-indexの後)"),
    # ★2026-12-26: ホームの一番上は表紙を大きく出す = 「coming soon」やロゴだけの仮の絵・肌の多い絵を、画像を見て外す(data/home-cover-ng.json)。
    #   新刊・アニメ・特集・全集のデータから選ぶので、いちばん最後。 終わったら一覧2枚(.cache/home-covers-b.png・-s.png)を目で見る。
    ("home-covers",       ["_gen-home-covers.py", "--sheet"],
     "ホームに出さない表紙 data/home-cover-ng.json(~1分・楽天の画像配信だけ。★ほかの全部の後)"),
]

# ★BookLive停止札(2026-08-31): 規制中はBookLive宛stepを自動skipして週次を完走させる。
#   旧挙動は該当stepの失敗で週次全体がABORTし、--skipで避けると次のln検査(旧8並列)に突っ込む罠だった。
#   BookLive宛stepが exit 2(=200/404以外の応答を検知)を返したら、idle-expandループと同様に
#   停止札を置いて以降のBookLive stepをskip・週次自体は続行する(ユーザ報告必須)。
BOOKLIVE_STEPS = {"tameshiyomi-harvest", "tameshiyomi-expand", "tameshiyomi-ln"}
BL_FLAGS = [ROOT / "docs" / "production-diagnostics" / "BOOKLIVE-BLOCKED.md",
            ROOT / ".cache" / "tameshiyomi" / "BLOCKED"]


def _booklive_blocked() -> bool:
    return any(p.exists() for p in BL_FLAGS)


def _place_booklive_flags(note: str) -> None:
    body = (f"at: {datetime.now(timezone(timedelta(hours=9))).strftime('%Y-%m-%d %H:%M')} JST\n"
            f"reason: 週次step1中にBookLiveから200/404以外の応答(exit 2)。{note}\n"
            "解除はユーザが『復帰した』と言った時だけ(手順=skill tameshiyomi-harvest の停止札節)。\n")
    for p in BL_FLAGS:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")


def run_step(name: str, argv: list[str], booklive: bool = False) -> None:
    t0 = time.time()
    print(f"\n{'=' * 70}\n▶ [{name}] {' '.join(argv)}\n{'=' * 70}", flush=True)
    # ★.ts の生成器は tsx で回す(本番と同じローダを使いたい物がある。 例= masters-json)。
    #   Windows の npx は npx.cmd なので shutil.which で実体を解決する。
    if argv[0].endswith(".ts"):
        npx = shutil.which("npx") or "npx"
        cmd = [npx, "tsx", str(ROOT / "scripts" / argv[0])] + argv[1:]
    else:
        cmd = [PY, str(ROOT / "scripts" / argv[0])] + argv[1:]
    r = subprocess.run(cmd, cwd=str(ROOT))
    if r.returncode != 0:
        if booklive and r.returncode == 2:
            _place_booklive_flags(f"step [{name}] が検知。")
            print(f"\n★[{name}] BookLive異常応答(exit 2) → 停止札を置いた。以降のBookLive stepは"
                  f"skipして週次は続行。★ユーザに報告すること。", flush=True)
            return
        if booklive:
            print(f"\n△[{name}] 失敗(exit {r.returncode})。BookLive stepはskip扱いで週次を続行"
                  f"(停止札による自己終了 or 個別バグ=ログ確認)。", flush=True)
            return
        print(f"\n✗ ABORT: step [{name}] failed (exit {r.returncode})。"
              f"直してから `--from {name}` で再開。")
        sys.exit(r.returncode or 1)
    print(f"✓ [{name}] done ({time.time() - t0:.0f}s)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="from_step", default=None, help="このstepから再開")
    ap.add_argument("--skip", default="", help="カンマ区切りで明示skip")
    ap.add_argument("--list", action="store_true", help="計画表示のみ")
    a = ap.parse_args()
    skip = {s.strip() for s in a.skip.split(",") if s.strip()}
    names = [n for n, *_ in STEPS]
    for bad in skip | ({a.from_step} if a.from_step else set()):
        if bad and bad not in names:
            print(f"ABORT: 不明なstep名 {bad} (候補: {', '.join(names)})")
            sys.exit(1)

    started = a.from_step is None
    plan = []
    for name, argv, desc in STEPS:
        if not started:
            started = name == a.from_step
        if started and name not in skip:
            plan.append((name, argv, desc))
    print(f"週次 手順1 事前再生成 (当月={YM} / {len(plan)}/{len(STEPS)} step)")
    for name, argv, desc in plan:
        mark = " ←skip予定(BookLive停止札)" if name in BOOKLIVE_STEPS and _booklive_blocked() else ""
        print(f"  [{name:<19}] {desc}{mark}")
    if a.list:
        return

    for name, argv, desc in plan:
        if name in BOOKLIVE_STEPS and _booklive_blocked():
            print(f"\n△ skip [{name}]: BookLive停止札あり(規制中)。解除はユーザ裁定のみ。", flush=True)
            continue
        run_step(name, argv, booklive=(name in BOOKLIVE_STEPS))
        if name == "cover-refresh":
            touched = ROOT / ".cache" / "cover-refresh-touched.txt"
            slugs = [l for l in touched.read_text(encoding="utf-8").splitlines() if l.strip()] \
                if touched.exists() else []
            if slugs:
                run_step("cover-refresh-promote",
                         ["_promote-bulk-v2.py", "--only-file", str(touched)])
                print(f"  (書影差し替え {len(slugs)} 頁を再生成)")
        if name == "cover-unreflected":
            # ★空の --only-file で promote を呼ばない(空--only=全消し事故の型)。非空の時だけ連鎖する。
            unref = ROOT / ".cache" / "cover-unreflected-slugs.txt"
            slugs = [l for l in unref.read_text(encoding="utf-8").splitlines() if l.strip()]                 if unref.exists() else []
            if slugs:
                run_step("cover-unreflected-promote",
                         ["_promote-bulk-v2.py", "--only-file", str(unref)])
                print(f"  (seed の書影が未反映だった {len(slugs)} 頁を再生成)")
        if name == "completion-released":
            # ★空の --only-file で promote を呼ばない(空--only=全消し事故の型)
            rel = ROOT / ".cache" / "completion" / "released-touched.txt"
            slugs = [l for l in rel.read_text(encoding="utf-8").splitlines() if l.strip()] if rel.exists() else []
            if slugs:
                run_step("completion-released-promote",
                         ["_promote-bulk-v2.py", "--only-file", str(rel)])
                print(f"  (発売された最終巻で完結にした {len(slugs)} 頁を再生成)")
        if name in ("author-roles", "author-keys"):
            # ★空の --only-file で promote を呼ばない(空--only=全消し事故の型)
            lst = ROOT / ".cache" / f"{name}-stems.txt"
            slugs = [l for l in lst.read_text(encoding="utf-8").splitlines() if l.strip()] if lst.exists() else []
            if slugs:
                run_step(f"{name}-promote", ["_promote-bulk-v2.py", "--only-file", str(lst)])
                print(f"  ({name}: {len(slugs)} 頁を再生成)")
        if name == "demographic-worklist":
            # ★対象読者の確かさAの自動適用(2026-12-15 ユーザ裁定)。空の --only-file で promote を呼ばない(空--only=全消し事故の型)
            dsa = ROOT / ".cache" / "demographic-seed-a.txt"
            slugs = [l for l in dsa.read_text(encoding="utf-8").splitlines() if l.strip()] if dsa.exists() else []
            if slugs:
                run_step("demographic-seed-a-promote",
                         ["_promote-bulk-v2.py", "--only-file", str(dsa)])
                print(f"  (対象読者 確かさA {len(slugs)} 頁を seed に書いて再生成)")

    print(f"\n{'=' * 70}\n✓ 手順1 完了。次: 生成物commit+push → art-books昇格diff確認 → "
          f"python scripts/_weekly-preflight.py --fix")


if __name__ == "__main__":
    main()
