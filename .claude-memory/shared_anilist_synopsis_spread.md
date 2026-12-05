---
name: shared_anilist_synopsis_spread
description: "AniList番号の共有で和訳あらすじが別の本に出る型=12/5是正(頁ごと>和訳の優先反転・本体でない188頁を遮断表で止める)。⏳本体不明7組・題が無関係の誤リンク/二重頁は未着手"
metadata:
  type: project
---

2026-12-05 キャッチSonnet点検で発見(楳図かずおこわい本 神罰/蛇が同じあらすじ=12頁が aid 33373 を共有)。

- 検出器は既存 `scripts/_audit-anilist-id-dup.py`(B扇形型=「誤りではないがsynopsisが全頁に乗る点は留意」と書いただけで未是正)。
- 12/5 実測: 共有組278(B扇形265組583頁・うちAniList和訳あらすじが乗る477頁)。題が同系166組366頁/題が無関係48組111頁(=誤リンク疑い[機動戦士ガンダム/ZがF90の番号・ラムちゃんの戦争→アラビアン狂想曲]と、英題/カナ題の二重頁疑い[COBRA/コブラ・らき☆すた/LUCKY STAR]が混在)。
- ★仕組みの穴: `_promote-bulk-v2.py:4367-4369` が aid 和訳を**無条件に**頁へ入れるので、synopsis-slug-ja(頁ごと)が在っても上書きされる = 全体で745頁(扇形だけなら17頁)。頁ごとに正しく書いても表示に出ない。
- 当初の案: ①優先順位を「頁ごと>AniList和訳」に反転(745頁の表示が変わる=Go要) ②扇形の非本体頁は anilist:false でなくあらすじだけ止める仕組み ③無関係48組は誤リンク/二重頁の per-case。

関連 [[catch_sonnet_tool_state]] [[feedback_one_bug_means_a_class]]

## 12/5 是正(ユーザ「直し方は任せる」)
- 見比べ14組: 和訳は英語版からの訳し戻しで人名・地名がずれる(卯月小春→こはる・結城葵→結木あおい・兎ノ花町→うさのはな町)= 頁ごと(日本語の紹介文から書く)が正確。
- promote: synopsis-slug-ja が入った頁には和訳を入れない + `data/seeds/anilist-synopsis-block.json` の頁には和訳を入れない(anilist_id/ジャンル/タグは残す)。予約頁の経路も同じ。
- 遮断表の生成器 `scripts/_gen-anilist-synopsis-block.py --apply`(入力= _audit-anilist-id-dup.py の tsv + AniList dump の題。頁題がAniListの題/別名と一致=本体)。188頁(155組)。本体不明7組は触らず docs/production-diagnostics/anilist-synopsis-block-noowner.tsv。
- catch-ja からこわい本の別巻収録作を書いた5件を除去(記録 anilist-synopsis-block-changelog.jsonl)。
- 遮断した頁のキャッチ82頁は和訳由来の疑い(重なり0.2以上)だが、続編に本編の前提=大外れでないので残した。
- 遮断188頁のうち181頁はあらすじが空になる → キャッチ+詳細の道具(catch-sonnet)の対象に入る。
- 反映: manga.v2 は事故復旧のフルpromoteで反映済み(遮断188を確認)。索引・本番R2は週次で。
