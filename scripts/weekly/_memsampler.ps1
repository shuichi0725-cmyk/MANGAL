# 空きメモリの記録係(2026-12-07)。ビルドとは別プロセスで動き、ビルドを止めない・待たせない。
#   用法: powershell -File _memsampler.ps1 -Log <出力tsv> -StopFile <このファイルが出たら終わる> [-MaxMinutes 240]
#   ★Start-Job で同じことをすると、WMI 起動の下で Stop-Job が返らず親が止まった(2026-12-07 試験で実踏)
#     → 完了印(.exit)が書かれなくなるので、独立プロセス+完了印を見て自分で終わる形にした。
#   ★メモリは WMI でなく性能カウンタで読む(WMI 起動の子から WMI を叩く形を避ける)。
param([string]$Log, [string]$StopFile, [int]$MaxMinutes = 240)
$c = New-Object System.Diagnostics.PerformanceCounter("Memory", "Available MBytes")
"at`tfree_mb`tnode_n`tnode_mb" | Out-File $Log -Encoding utf8
$deadline = (Get-Date).AddMinutes($MaxMinutes)
while ((Get-Date) -lt $deadline) {
    if (Test-Path $StopFile) { break }
    $nodes = @(Get-Process node -ErrorAction SilentlyContinue)
    $nm = [int](($nodes | Measure-Object WorkingSet64 -Sum).Sum / 1MB)
    "$(Get-Date -Format s)`t$([int]$c.NextValue())`t$($nodes.Count)`t$nm" | Out-File $Log -Append -Encoding utf8
    Start-Sleep -Seconds 30
}
