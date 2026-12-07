# 週次蒸留 手順4 R2同期(WMI でデタッチ起動する本体)。2026-12-07 .cache/_r2sync.ps1 から git 管理へ移した。
#   出力: .cache/r2sync.log / .exit / .time
#   ★パスはこのファイルの場所から決める(PC を移っても書き直さない)。
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
$OutputEncoding=[System.Text.Encoding]::UTF8
$env:PYTHONUTF8="1"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $Root
$Cache = Join-Path $Root ".cache"
Remove-Item (Join-Path $Cache "r2sync.exit") -Force -ErrorAction SilentlyContinue
"START=$(Get-Date -Format s)" | Out-File (Join-Path $Cache "r2sync.time") -Encoding utf8
python -u -X utf8 scripts\_r2-sync.py --bucket mangal-site --prune 2>&1 | Out-File (Join-Path $Cache "r2sync.log") -Encoding utf8
$code = $LASTEXITCODE
"END=$(Get-Date -Format s)" | Out-File (Join-Path $Cache "r2sync.time") -Append -Encoding utf8
"EXIT=$code" | Out-File (Join-Path $Cache "r2sync.exit") -Encoding utf8
