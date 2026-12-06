---
name: split_mix_followup_2026_12_06
description: カムイ外伝型の横展開(断片頁/同名別作の混入)の進捗。検出器#38 subset-pages。8/17ギャラ型一括canonicalが同名別作を凍結していた
metadata:
  type: project
---
2026-12-06 カムイ外伝の分裂(第1部/第2部/全集だけ)を1頁化した後、同じ型を全頁で洗った(docs/production-diagnostics/split-mix-2026-12-06/)。

済: カムイ外伝1頁化・カムイ伝全集第2部統合 / ワイルド7年別4頁の再廃止(8/8廃止がpage-dedup未登録でフルpromote復活していた) /
同名別作の除去5頁(光る風・姫・春日局[池田/横山分のみ]・新選組[黒鉄/手塚]・聖魔伝[主版が氷栗優だった→石川賢サンコミックスを主版]) /
検出器 #38 `_audit-subset-pages.py`(RESURRECTED/FRAGMENT/FOREIGN)。

**Why:** 根本原因は 2026-08-17「ギャラ型是正(一括)」の canonical が種2クラスタの同名別作 run をそのままタブに凍結したこと(percase-fix の NEVER「汚染ごと凍結しない」違反)。canonical後勝ちなので直す場所は canonical 本体。
**How to apply:** ⏳残り= ウルトラセブン2頁(桑田次郎/一峰大二/抜山敏弘/福元一義ほか4人以上が両頁に同じ版一式=1件ずつ解く大仕事) /
春日局の残りタブ(わたなべまさこ名作集・Youコミックスデラックス・アイランド・Goma・角川1988=自頁なし=外すと情報が消えるので要per-case) /
新選組の残り(バーガーSC・星雲社・ダイヤモンド等の作者未確認) / 戦国自衛隊(森秀樹2014 SPコミックスが田辺節雄頁の通常版=別作品の疑い・8/17ノートは同一作扱い=要確認) /
FRAGMENT 13(怪物くん・イヤハヤ南友・柳生十兵衛死す・水滸伝・ゴールド・バード・青竜 等=統合候補) / run分割 約8(アドニス・虹色のトロツキー・ブヤ 等) /
override内別版混在2(あばしり一家2-4巻=1986再刊・81番地の犬=スコラ/あおば混在)。
★8/17一括 canonical は他にも同名別作を抱えている可能性が高い(自頁が無い別作は#38に出ない)。canonical タブの楽天著者≠頁著者で洗うのが次の手。
関連: [[spec_field_origins_pilot]] [[drop_page_redirect_chain]] [[feedback_dont_repeat_regrouping_error]]
