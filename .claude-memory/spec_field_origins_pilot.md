---
name: spec_field_origins_pilot
description: 仕様書の試作第1弾(頁の欄ごとの出どころ表)=docs/spec-page-field-origins.md。seedキー約束の割れで届かないseedを発見・未修正
metadata:
  node_type: memory
  type: project
  originSessionId: 75064911-1e89-45ba-b5ad-c734776eb49d
  modified: 2026-12-06T05:03:02.135Z
---

2026-12-06、ユーザ「仕様書を作ると問題が出るか」→試作。promote本流を読み `docs/spec-page-field-origins.md` に欄ごとの優先順+seedキー約束表+問題10件。

⏳未修正(ユーザ裁定待ち): ①公開slugで書かれSRCで引かれ死蔵 catch46/synopsis-slug44/genre-enrich46/volume-exclude3(花の慶次v20・カムイ外伝2冊が本番に残存) ②author-overrides 9件死蔵(ゲーム屋ブッちゃけライフ=本番(unknown)) ③4660行 seed_keep がedition-overridesをSRCで引く(潜在) ④⑤publisher再計算の穴 ⑥canonicalが既存aizobanを捨てる(要検証)。
**Why:** seedごとにキー(SRC/公開slug)の引き方がばらばらで文書化されていない=改名頁で静かに死ぬ型。
**How to apply:** 直すなら全slugキーseedを両キーで引く共通関数へ([[edition_overrides_key_is_public_slug]] [[edition_canonical_key_is_src_slug]] [[skill_rule_without_implementation]])。仕様書の続き(予約頁合流経路・索引/ビルド側)は未着手。
