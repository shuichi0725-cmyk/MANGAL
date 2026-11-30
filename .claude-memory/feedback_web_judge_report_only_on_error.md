---
name: feedback_web_judge_report_only_on_error
description: ★Web材料判定は報告しない。エラーで止まった時だけ短く報告(途中経過・正常終了も言わない・聞かれたら答える)
metadata:
  type: feedback
---
「Web材料判定して」を流している間、途中経過・1作ごとの結果・正常終了は**報告しない**。報告するのは**エラーで止まった時だけ**(何作目・理由・済んだ数を短く)。正常終了の中身は聞かれた時だけ答える。

**Why:** 2026-12-01 ユーザ「細かな報告をやめたい。やめろと言っても報告する。エラー出て止まったときのみ報告するようにしてほしい」。Monitor が ✔ を拾うたびに通知→報告になっていた。

**How to apply:** Monitor のフィルタは `止める|Traceback|Error` だけ(✔・個々の✖・終わり は拾わない)。skill web-material の判定節に同じ規定を書いた。日次蒸留の「途中報告なし」([[feedback_daily_distill_no_drafts_quiet]])と同じ系統。
