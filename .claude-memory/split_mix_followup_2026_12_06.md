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
断片頁10=12/6統合済(page-dedup登録・#38はFRAGMENT/FOREIGN/RESURRECTEDとも0に)+グランプリ天国をLAP1-7/クラシック1-2に組み直し+Duel Masters LOST断罪の少年を正しい巻9784091543646に差し替え(catch/synopsisも書き直し)。★slug付け替え候補(統合で無印側を落とした): yagyuu-juubei-shisu-2015→無印 / kaibutsu-kun-1988→無印 / bird-black-maaketto→bird-black-market(要ユーザ裁定)。戦国自衛隊=12/6作画者で分離済(田辺節雄/森秀樹)。春日局・新選組の残りタブ=12/6済(手塚分はshinsengumi-tezuka-1967へextra-editions)。ウルトラセブン2頁=作画者別に分離済(12/6・NDL全件データで全ISBN著者確認)。★新規登録候補(頁なし・外した): Comic's☆ウルトラ大全集 ウルトラセブン1「古都に燃ゆ」9784871203241(原作抜山敏弘・脚本熊谷淳・作画あきやま耕輝・リム出版1992)/講談社テレビコミックス ウルトラセブン上下 9784063774948・955(福元一義・伊東章夫・中沢啓治・2016)/ 上原総美『春日局』角川1988 9784048521550 / 橋田寿賀子・手塚プロ『春日局』NHK大河ドラマ・コミック上中下1989 9784140051399・405・412 / わたなべまさこ『春日局』ホーム社1999 9784834281897・903+Youコミックスデラックス1989(ISBNなし)/ 植木金矢『新選組』朱鳥社2004 9784434040108。(池田理代子 春日局 アイランドprimo select=コンビニ廉価=除外方針②で登録しない)
★NDL照会は先に手元の全件データ `.cache/ndl-dump/all.jsonl.gz` を引く(live は429になる・12/6実踏)。
**How to apply:** ⏳残り=
戦国自衛隊(森秀樹2014 SPコミックスが田辺節雄頁の通常版=別作品の疑い・8/17ノートは同一作扱い=要確認) /
run分割 約8(アドニス・虹色のトロツキー・ブヤ 等) /
override内別版混在2(あばしり一家2-4巻=1986再刊・81番地の犬=スコラ/あおば混在)。
★8/17一括 canonical は他にも同名別作を抱えている可能性が高い(自頁が無い別作は#38に出ない)。canonical タブの楽天著者≠頁著者で洗うのが次の手。
関連: [[spec_field_origins_pilot]] [[drop_page_redirect_chain]] [[feedback_dont_repeat_regrouping_error]]
