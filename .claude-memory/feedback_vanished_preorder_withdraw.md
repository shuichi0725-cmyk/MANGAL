---
name: feedback_vanished_preorder_withdraw
description: "楽天から消えた予約は確認を取らずに下げ、復活したらまた出す(2026-12-27 ユーザ裁定・今後もこの対応)=調べた時の事実を頁に反映する"
metadata:
  type: feedback
---

楽天の予約から消えた本は、確かめた上で**聞かずに下げる**。復活したらまた出す。

**Why:** ユーザ「消えたのであれば消して!復活したらまた出して。今後このような対応で問題ない。調べたときの事実を反映させるという意味」(2026-12-27)。
**How to apply:** 道具= `scripts/_preorder-withdraw.py`(下げる=日次の手順10.6b / 戻す=`--revive` 手順1c)。照会の失敗は「消えた」と扱わない。同じ題の別ISBNが在れば付け替え=差し替える。
発売済みの本や、壊れているだけの頁は対象外 [[never_delete_because_broken]] [[feedback_absence_needs_verification]]。
