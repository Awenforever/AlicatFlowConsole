
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\launch.log'
"launch start $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
$repo = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console'
$pythonw = Join-Path $repo '.venv\Scripts\pythonw.exe'
$env:ALICAT_FLOW_CONSOLE_HOME = Join-Path $repo 'runtime'
Get-Process AlicatFlowConsole -ErrorAction SilentlyContinue | Stop-Process -Force
Get-Process pythonw -ErrorAction SilentlyContinue | Where-Object { $_.Path -like '*alicat-flow-console*' } | Stop-Process -Force
Start-Sleep -Seconds 2
try {
  $p = Start-Process -FilePath $pythonw -ArgumentList '-m','alicat_console.app','--demo' -WorkingDirectory $repo -PassThru -ErrorAction Stop
  "spawned $($p.Id)" | Out-File -LiteralPath $log -Append -Encoding utf8
} catch {
  "spawn failed: $($_.Exception.Message)" | Out-File -LiteralPath $log -Append -Encoding utf8
}
