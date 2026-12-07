# 週次蒸留 手順3 フルビルド(WMI でデタッチ起動する本体)。2026-12-07 .cache/_wkbuild.ps1 から git 管理へ移した。
#   起動: skill weekly-distill 手順3 の Invoke-CimMethod(-File にこのファイル)。
#   出力: .cache/weekly-build.log / .exit / .time(開始・終了時刻) / weekly-mem.log(空きメモリの記録)
#   ★パスはこのファイルの場所から決める(PC を移っても書き直さない)。
[Console]::OutputEncoding=[System.Text.Encoding]::UTF8
$OutputEncoding=[System.Text.Encoding]::UTF8
$env:PYTHONUTF8="1"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
Set-Location $Root
$Cache = Join-Path $Root ".cache"
Remove-Item (Join-Path $Cache "weekly-build.exit") -Force -ErrorAction SilentlyContinue
"START=$(Get-Date -Format s)" | Out-File (Join-Path $Cache "weekly-build.time") -Encoding utf8

$env:MANGAL_DATA_DIR = Join-Path $Cache "proddata"
$env:NODE_OPTIONS = "--max-old-space-size=12288"   # ★必須(既定~4GBではコンパイル段で code 134)

# ★空きメモリの記録は別起動(scripts/weekly/_memsampler.ps1 を同じく WMI から)。2026-12-07 実踏:
#   WMI 起動の PowerShell の中から Start-Job / Start-Process で子を起こすと止まったまま返らない
#   (= この後の .exit が書かれなくなる)ので、ここでは起動しない。起動コマンドは skill weekly-distill 手順3。

# ★全作品の前処理(2026-12-06 メモリ不足対策・案2)。失敗してもビルドは従来どおり進む(結果は同一)
$Bundle = Join-Path $Cache "manga-bundle.ndjson"
node scripts\_build-manga-bundle.cjs "$env:MANGAL_DATA_DIR" "$Bundle" 2>&1 | Out-File (Join-Path $Cache "weekly-bundle.log") -Encoding utf8
if ($LASTEXITCODE -eq 0) { $env:MANGAL_MANGA_BUNDLE = $Bundle }

npx next build 2>&1 | Out-File (Join-Path $Cache "weekly-build.log") -Encoding utf8
$code = $LASTEXITCODE

"END=$(Get-Date -Format s)" | Out-File (Join-Path $Cache "weekly-build.time") -Append -Encoding utf8
"EXIT=$code" | Out-File (Join-Path $Cache "weekly-build.exit") -Encoding utf8
