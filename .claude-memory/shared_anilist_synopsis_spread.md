---
name: shared_anilist_synopsis_spread
description: "⏳AniList番号を複数頁が共有→和訳あらすじが別の本にも出る型(扇形477頁)+promoteが頁ごとあらすじ(synopsis-slug-ja)を無条件に上書き(745頁)。裁定待ち"
metadata:
  type: project
---

2026-12-05 キャッチSonnet点検で発見(楳図かずおこわい本 神罰/蛇が同じあらすじ=12頁が aid 33373 を共有)。

- 検出器は既存 `scripts/_audit-anilist-id-dup.py`(B扇形型=「誤りではないがsynopsisが全頁に乗る点は留意」と書いただけで未是正)。
- 12/5 実測: 共有組278(B扇形265組583頁・うちAniList和訳あらすじが乗る477頁)。題が同系166組366頁/題が無関係48組111頁(=誤リンク疑い[機動戦士ガンダム/ZがF90の番号・ラムちゃんの戦争→アラビアン狂想曲]と、英題/カナ題の二重頁疑い[COBRA/コブラ・らき☆すた/LUCKY STAR]が混在)。
- ★仕組みの穴: `_promote-bulk-v2.py:4367-4369` が aid 和訳を**無条件に**頁へ入れるので、synopsis-slug-ja(頁ごと)が在っても上書きされる = 全体で745頁(扇形だけなら17頁)。頁ごとに正しく書いても表示に出ない。
- 案(ユーザ未裁定): ①優先順位を「頁ごと>AniList和訳」に反転(745頁の表示が変わる=Go要) ②扇形の非本体頁は anilist:false でなくあらすじだけ止める仕組み ③無関係48組は誤リンク/二重頁の per-case。

関連 [[catch_sonnet_tool_state]] [[feedback_one_bug_means_a_class]]
