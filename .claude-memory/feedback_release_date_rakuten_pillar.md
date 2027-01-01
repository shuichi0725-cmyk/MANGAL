---
name: feedback_release_date_rakuten_pillar
description: "★発売日の情報源の柱は楽天=楽天の発売日が変わったら聞かずに合わせる(2027-01-01 ユーザ裁定)"
metadata:
  type: feedback
---

ユーザ「基本発売日の情報源の柱は楽天である。楽天の情報が変わったのならそれにあわせて良い。」(2027-01-01)

**Why:** 国会図書館の日付は奥付日や古い予定日で、店頭の日と違う。保留にして聞くのは手間を増やすだけ。
**How to apply:** `_apply-preorder-date-drift.py` はこの裁定どおり(国会との一致を求めない)。1〜2日の差も、元が楽天の値なら発売済みでも合わせる。止めるのは 未定の仮の日付・同じISBNが2頁・発売済みで元が楽天でない昔の本・固定頁 overrides(手で直す)だけ。関連 [[daily_2026_12_11_carryover]] [[feedback_vanished_preorder_withdraw]]
