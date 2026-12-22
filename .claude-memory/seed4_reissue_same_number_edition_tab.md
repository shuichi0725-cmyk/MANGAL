---
name: seed4_reissue_same_number_edition_tab
description: 別レーベル/別社の全巻再刊が種4(standard)に入ると旧版と同巻番号で描画ガードに隠れる→種4行に edition_type/edition_label/imprint を付けて版タブにする(12/10 名探偵マーニー・今どきの若いモンは)
metadata:
  type: project
---

2026-12-10 ユーザ「版タブたして」で是正。楽天予約①が再刊(名探偵マーニー=チャンピオンREDコミックス版1-12 / 今どきの若いモンは=一迅社→Cygames版1-6)を**続巻として種4 standard** に入れ、旧版と同じ巻番号なので promote の同番号ガードで**黙って出なかった**(8〜9月から。日次の「requeued 続巻が頁に無い」28件の中身)。旧版の続きに見えた巻(マーニー12・2027年)も実は新版の巻だった。

**How to apply:**
- 見分け方 = ISBN の出版者記号・連番が旧版と別系列+レーベル/社が違う+発売が数か月で全巻。
- 直し方 = `volumes-supplement-auto.yml` の該当行に `edition_type: shinsoban` + `edition_label: <レーベル名>版` + `imprint:` を付ける(promote が新しい版グループを作る=[[edition_overrides_key_is_public_slug]] は不要)→ `_reflect-targeted.py --only`。記帳 = edition-fix-changelog op=seed4_move_to_edition_tab。
- ★根治は未着手: 分類器/`_preorder-apply-zokkan.py` は再刊を続巻と区別できない(同巻番号ゲートは「頁standardに既在」で止めるはずだが、全巻同時の再刊は種4同士で通る)。同型が日次の「頁に無い続巻」に出たらこの手で直す。
