---
name: build-routes-need-node-options
description: 【型・封鎖済】next build を起こす経路は3つ。NODE_OPTIONS=--max-old-space-size=12288 が無い経路は code:134 でOOM死する
metadata:
  type: project
---

V8の既定ヒープ(~4GB)ではMANGALのコンパイル段が落ちる。症状 = `Next.js build worker exited with code: 134`
(ログが数KBしか出ないので原因が見えにくい)。**12288MB 指定で通る**(搭載31GB・ワーカー実測6.5GB)。

**build を起こす経路は3つある。新しい経路を足したら必ず入れる**:
1. 週次蒸留 … `.cache/_wkbuild.ps1` の `$env:NODE_OPTIONS`
2. 機能蒸留 … `scripts/_deploy-feature.py`(`benv.setdefault`)
3. 差分反映 … `scripts/_deploy-differential.py` ← ★**ここだけ抜けていた**(2026-09-22 実踏で是正)

1と2に在って3に無い、という形だったので **grep で3経路を突き合わせる**のが早い:
`grep -n "NODE_OPTIONS\|max-old-space" scripts/_deploy-*.py .cache/_wkbuild.ps1`

**2026-12-06 追加(メモリ不足対策)**: 3経路には `NODE_OPTIONS` に加えて **全作品の前処理**も入れる:
`node scripts/_build-manga-bundle.cjs <データdir> .cache/manga-bundle.ndjson` → env `MANGAL_MANGA_BUNDLE`(差分反映・機能蒸留は .py に結線済、週次は git 管理外の `.cache/_wkbuild.ps1` に手で入れた)。
無くても結果は同一(遅いだけ)。ワーカー本数は `next.config.ts` の `experimental.cpus`=min(8, コア-1)、env `MANGAL_BUILD_CPUS` で上書き。
実測: ワーカー1本の全件読込 178秒→11.5秒・loadAllManga 結果ハッシュ一致。⏳初回の週次で空きメモリの底・所要・300秒超過数を記録。
