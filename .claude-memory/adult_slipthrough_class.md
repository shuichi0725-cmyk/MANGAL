---
name: adult-slipthrough-class
description: 成年すり抜け型=adult signalがimprint文字列内の社名一致のみで、ブランドimprint(バベルコミックス等)がscore0素通り。除外はforce_adult:true
metadata: 
  node_type: memory
  type: project
  originSessionId: 7b577e00-f57a-4227-841a-32fbd1f45c6c
---

2026-07-11確立(獣耳のリコリス=ユーザ発見が起点)。

- **穴の構造**: 種2 adult_score の publisher signal は「adult_publishers(21社) の社名が editions.imprint 文字列に含まれるか」だけ。成年専業社のブランドimprint(文苑堂=バベルコミックス等)は score=0 で素通りし全年齢として掲載される。
- **per-case封鎖**: `data/seeds/adult-overrides.yml` に **`force_adult: true`** entry(2026-07-11 promoteに実装済・従来はfalse=非adult方向のみだった)。頁除去は `_reflect-targeted.py --drop <stem>`。
- **裁定済4 drop**: 獣耳のリコリス(文苑堂)/ごまんえつ(文苑堂・genre誤分類gourmetだった)/未成熟(久保書店・ユーザ裁定)/あべもりおか(仮)Ex(ヒット出版社・ユーザ裁定)。**存置2**: 赫赫・身代わりなんてお断り(一般BL=茜新社opera/一水社は兼業)。
- **残triage**: `docs/production-diagnostics/adult-slipthrough-triage.tsv` = 成年21社publisherの本番頁871件を T1専業277/T2兼業+書影全滅115/T3弱472 に層別済。**一括drop禁止**(赤塚トリビュート/楽園系など全年齢混在)=全件目視 or レビューUI待ち。
- **ユーザのヒューリスティック**: 近年発行+ISBN有+楽天画像無し = ①ISBN誤り ②版元変更/入手不可(冬水社POD型) ③成年判定 のいずれか。店舗間で判定が割れる境界作あり(Amazon非成年でも楽天撤去)。Kobo含め不在確認してから裁定を仰ぐ。

[[feedback-one-bug-means-a-class]] [[adult-signal-dbsearch]]

## 2026-07-11 追記: あぶり出し37頁=全消化済み
- **検出パイプライン確立**: ①成年専業imprint特定(種2全imprint×本番頁突合。バベルコミックス等カナブランドが穴) → ②楽天サイト隔離プローブ(`books.rakuten.co.jp/search?sitem=<ISBN>` の「アダルトジャンルでは」文字列。**アダルトジャンルはAPI完全不可視**=ジャンル木にすら無い) → ③TinyFishでdbsearch成年DB照合(site:adultcomic.dbsearch.net 題+著者) → ④Amazonゲートプローブ(匿名dp=一般200/成年404。ISBN10要変換)。
- 裁定: 35頁force_adult+ice-lolly+ゲームコミックコレクション(=実はゲームアンソロ。楽天棚割りの雑さで混入=非成年の偽陽性1件)。
- **書影の裏技**: 楽天隔離商品もCDN画像は生きている(`cabinet/{isbn[-4:]}/{isbn13}_1_2.jpg`型をHEAD200+目視で採用可。身代わりなんてお断りで実証)。
- ストア判定は割れる(Amazonのみ一般=りとうのうみ/ぱら★いぞ等)。ユーザ方針=「みんな怪しいなら全drop」。BLの楽天隔離は過剰適用なのでBLレーベルは候補に入れない。

## 2026-12-12 追記: MADB本単位の成年指定で全頁を照合(第2の網)
- 発端: エンジェル・ブラッド(adult_score=0)のすり抜け → ユーザ「1」= MADB raw の `schema:contentRating`/description「成年コミック」(本単位・日本の成年マーク=一次情報)と本番頁の ISBN を突合。dbsearch は robots.txt で Claude 系を全拒否=使えない。
- 道具 = `scripts/_audit-adult-madb-slipthrough.py`(読み取りのみ・1パス)→ `docs/production-diagnostics/adult-madb-slipthrough(-groups).tsv`。MADB 1.2.21=既知ISBN 356,631/成年 7,628 → 本番64頁。
- 裁定「1全部 2残す 3残す 4drop」(e1f2d07fc9): A=全巻成年×成年系版元 45頁drop(楽天に古い成年本が残る10頁も)/B=大手一般版元で全巻成年(TO HEAVEN 講談社・ヘビィメタ女子高生 スコラ)=残す/C=一部の巻だけ成年15頁(お元気クリニック・百八の恋等=巻・版単位の成年)=残す/D=Change!(5/31 force_adult:false)を覆して drop(true が優先)。
- ★罠: 「全巻成年」でも頁の名義が別作品のことがある = sakura-2020(西加奈子原作さくら 小学館2020)にいずみきょうた『Sakura』(成年)が題一致で混入 → drop せず merge-exceptions [44800,132504]+volume-exclude で巻だけ外した。見分け方 = 頁の `_skey` の series が巻の series に無い。
- ★検算: drop 後 `promote --dry-run --only <stems>` で dropped_adult=件数・regenerated 0 を確認(終わったら git clean+checkout data/manga.dryrun)。
- ⏳次の MADB raw(1.2.22〜)を入れたら再実行し、新規の「全巻成年」だけ1件ずつ裁定。
