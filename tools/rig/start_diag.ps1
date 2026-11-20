
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\app-start.log'
$repo = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console'
"start $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
Get-Process pythonw,python -ErrorAction SilentlyContinue | Where-Object { $_.Path -like '*alicat-flow-console*' } | Stop-Process -Force
Start-Sleep -Seconds 2
$py = Join-Path $repo '.venv\Scripts\python.exe'
Push-Location $repo
$p = Start-Process -FilePath $py -ArgumentList '-m','alicat_console.app','--demo','--config','runtime\cfg-wide.json' -PassThru -RedirectStandardError (Join-Path $repo 'runtime\app-stderr.log') -RedirectStandardOutput (Join-Path $repo 'runtime\app-stdout.log') -WindowStyle Hidden
Pop-Location
"pid=$($p.Id)" | Out-File -LiteralPath $log -Append -Encoding utf8
Start-Sleep -Seconds 10
$alive = Get-Process -Id $p.Id -ErrorAction SilentlyContinue
"alive=$([bool]$alive) hwnd=$($alive.MainWindowHandle)" | Out-File -LiteralPath $log -Append -Encoding utf8
