
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\shot-mode.log'
"start $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
$repo = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console'
$py = Join-Path $repo '.venv\Scripts\pythonw.exe'
Set-Location $repo
& $py -m alicat_console.app --demo --config 'runtime\cfg-wide.json' --screenshot 'runtime\shot-chrome-real.png' --screenshot-delay 8000 --screenshot-size 1280x860 2>&1 | Out-File -LiteralPath $log -Append -Encoding utf8
"exit=$LASTEXITCODE" | Out-File -LiteralPath $log -Append -Encoding utf8
