---
name: cover_visual_judge_survey
description: 書影の差し替えを「見た目」で判定する調査(12/6)。版数上げの21%は同じ絵の上げ直し・ロゴ型jpgは画素の偏りで検出可。12/6 道具化済(scripts/_cover_visual.py・週次とアイドル⑩で共有)
metadata:
  type: project
---
2026-12-06 直近300件の「発売後差し替え追従」(cover-override.jsonl)の旧/新画像を楽天画像配信から取得して判定。
- 結果: 旧なし→仮114 / 仮→実106 / **実→実で同じ絵64(21%)** / 実→実で違う絵8(帯の追加など本物の変更) / 旧なし→実8。実→仮(劣化)0。
- 楽天の版数URL(_1_21,_1_29…)は別ファイルとして残り続ける(古いURLも200・存在しない版数は404)= 同じ絵の版数上げを追う必要はない。
- 仮書影の判定式(URL形でなく画素): 120x180縮小・RGB上位3bit量子化で「上位2色の割合≥0.78 かつ 彩度>40の画素≤10% かつ 最多色が明るい」= 仮。
  .gif文字書影(0.85〜0.95)・ロゴjpg(DC NEXT coming soon / B's-LOG COMICS / MGC Beat's・0.82〜0.92)を検出、暗い単色背景の実書影(0.80・最多色が黒)は実と判定。
- 同じ絵 = 16x16 dHash のハミング距離≤8。
**Why:** URL形だけでは「ロゴ/文字だけのjpg」を見分けられず、同じ絵の上げ直しでも頁再生成が走っていた(週次 cover-refresh 630件/回・アイドル⑩も同じ)。
**How to apply:** 12/6 実装済 = `_cover_visual.decide(cur,new)`。判定不能は従来動作。--dry で確認可(週次60件 dry = 仮→実4/同じ絵3/違う絵2)。閾値を変える時は300件の判定表で回帰を見る。元の方針: 週次 `_cover-release-refresh.py` とアイドル⑩ `_placeholder-cover-refresh.py` で判定関数を共有し、ISBN別の判定台帳を持つ。関連 [[cover_release_refresh_can_downgrade]] [[placeholder_gif_old_layer_kobo_route]]
