# 週次蒸留 手順1 事前再生成(WMI でデタッチ起動する本体)。2026-12-10 新設。
#   出力: .cache/weekly-step1.log(UTF-8・_weekly-status / _weekly-record が読む) / weekly-step1.exit
#   ★ツールの run_in_background は約10分で親ごと kill されるので、約1時間の手順1もこれで起こす。
#   ★パスはこのファイルの場所から決める(PC を移っても書き直さない)。
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
$OutputEncoding=[System.Text.Encoding]::UTF8
$env:PYTHONUTF8="1"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $Root
$Cache = Join-Path $Root ".cache"
Remove-Item (Join-Path $Cache "weekly-step1.exit") -Force -ErrorAction SilentlyContinue
# ★Out-File でなく cmd のリダイレクト: PowerShell 5.1 の *> / Out-File は UTF-16 で書き、記録係が読めない(2026-12-10 実踏)
cmd /c "python -u -X utf8 scripts\_weekly-step1.py > .cache\weekly-step1.log 2>&1"
$code = $LASTEXITCODE
"EXIT=$code" | Out-File (Join-Path $Cache "weekly-step1.exit") -Encoding ascii
