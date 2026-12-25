# 検索エンジンへの知らせ(IndexNow)を最後まで流す本体(WMI でデタッチ起動する)。2026-12-26 新設。
#   なぜ: 画面の作りを変えた週は全ページの中身が変わり、知らせ待ちが約9.8万件になる(1件ずつ古い控えも消すので約1時間)。
#         finalize の中で前面で待つと道具の時間切れ(10分)で途中で死ぬ。
#   出力: .cache/indexnow-drain.log / .exit
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
$OutputEncoding=[System.Text.Encoding]::UTF8
$env:PYTHONUTF8="1"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $Root
$Cache = Join-Path $Root ".cache"
Remove-Item (Join-Path $Cache "indexnow-drain.exit") -Force -ErrorAction SilentlyContinue
python -u -X utf8 scripts\_indexnow.py --drain --purge 2>&1 | Out-File (Join-Path $Cache "indexnow-drain.log") -Encoding utf8
"EXIT=$LASTEXITCODE" | Out-File (Join-Path $Cache "indexnow-drain.exit") -Encoding utf8
