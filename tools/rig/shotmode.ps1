
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\shot-mode.log'
"start $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
$repo = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console'
$py = Join-Path $repo '.venv\Scripts\python.exe'
$env:ALICAT_FLOW_CONSOLE_HOME = Join-Path $repo 'runtime'
Set-Location $repo
& $py -m alicat_console.app --demo --config 'runtime\cfg-grid.json' --screenshot 'runtime\shot-grid-online-real.png' --screenshot-delay 9000 --screenshot-size 1280x900 2>&1 | Out-File -LiteralPath $log -Append -Encoding utf8
"online=$LASTEXITCODE" | Out-File -LiteralPath $log -Append -Encoding utf8
& $py -m alicat_console.app --config 'runtime\cfg-offline.json' --screenshot 'runtime\shot-grid-offline-real.png' --screenshot-delay 9000 --screenshot-size 1280x900 2>&1 | Out-File -LiteralPath $log -Append -Encoding utf8
"offline=$LASTEXITCODE" | Out-File -LiteralPath $log -Append -Encoding utf8
"done $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Append -Encoding utf8
