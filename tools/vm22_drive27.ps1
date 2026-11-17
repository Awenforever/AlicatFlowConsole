
$ErrorActionPreference = 'Continue'
$base = 'C:\Users\Public\alicat'
$log  = Join-Path $base 'drive27.log'
function L($m) { Add-Content -LiteralPath $log -Value ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss.fff'), $m) -Encoding UTF8 }
Set-Content -LiteralPath $log -Value 'start' -Encoding UTF8
$exe = Join-Path $base 'app\AlicatFlowConsole\AlicatFlowConsole.exe'
if (-not (Test-Path -LiteralPath $exe)) { L 'exe-missing'; exit }
L ('exe-sha=' + (Get-FileHash -LiteralPath $exe -Algorithm SHA256).Hash)
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2
$env:ALICAT_FLOW_CONSOLE_HOME = (Join-Path $base 'home')
$p = Start-Process -FilePath $exe -ArgumentList @('--self-test') -NoNewWindow -Wait -PassThru
L ('selftest=' + $p.ExitCode)

