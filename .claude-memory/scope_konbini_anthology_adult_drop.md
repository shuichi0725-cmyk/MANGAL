---
name: scope_konbini_anthology_adult_drop
description: コンビニ限定は絶対drop・アンソロジー疑い/成人向け疑いもdrop(2026-12-21 ユーザ裁定・「本当にあった」系120頁で実施)
metadata:
  node_type: memory
  type: feedback
  originSessionId: 755047e6-7296-4808-a51c-66191261d420
  modified: 2026-12-21T08:52:46.204Z
---

ユーザ裁定(2026-12-21):「**コンビニ限定は絶対ドロップ**」「アンソロジー疑い、かつ成人向け疑いもドロップ」→「進めて」。

**Why:** 本番で「本当にあった」を検索すると、実話誌の再録アンソロジー(竹書房ぷち/メガ盛・芳文社〜盛!〔生〕・講談社の読者体験もの)と
コンビニ廉価版(SP pocket wide・蒼コミックスBLACK BUNKO・ぷちの単著再録)が126頁中120頁を占めていた。6/19の「アンソロはシリーズ単位でまとめる」より新しい方針。

**How to apply:**
- 仕分けの決め手 = 1冊の作家数(頁の authors 4人以上)/楽天 author が「アンソロジー」「〜他」/著者「オムニバス」/廉価判型レーベル/H体験談系。
- 残すのは単著の連載・単著本(楽天題が「作家名の〜」・通常レーベル・通常価格)。例: 田島みるくの本当にあった愉快な話・霊媒先生・フォロワーさんの本当にあった怖い話。
- 外し方 = 種2逆引き series_key を non-manga-drop.yml(reason anthology_multi_artist / konbini_reprint / adult_suspect)+ changelog → `_reflect-targeted.py --drop`。予約頁は preorder-pages を git rm + preorder-deny.jsonl。
- 表 = docs/production-diagnostics/hontou-ni-atta-drop-2026-12-21.tsv(commit f851673b21 の次)。

関連: [[exclusion_priority_policy]] [[konbini_sweep_2026_08_state]] [[amecomi_drop_tsv_not_wired]] [[drop_page_redirect_chain]]
