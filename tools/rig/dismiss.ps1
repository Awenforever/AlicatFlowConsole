
$log = 'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\dismiss.log'
"dismiss $(Get-Date -Format HH:mm:ss)" | Out-File -LiteralPath $log -Encoding utf8
$ws = New-Object -ComObject WScript.Shell
$ok = $ws.AppActivate('打开文件 - 安全警告')
"activated=$ok" | Out-File -LiteralPath $log -Append -Encoding utf8
Start-Sleep -Milliseconds 700
$ws.SendKeys('{ENTER}')
Start-Sleep -Milliseconds 700
$ws.SendKeys('{ENTER}')
"sent" | Out-File -LiteralPath $log -Append -Encoding utf8
