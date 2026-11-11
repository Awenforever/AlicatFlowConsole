$ErrorActionPreference = 'Continue'
$inner = 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\alicat-test\vm_capture2.ps1'
$tr = 'cmd /c "' + $inner + '"'
schtasks /delete /tn AlicatCap2 /f 2>&1 | Out-Null
$create = schtasks /create /tn AlicatCap2 /tr $tr /sc once /st 23:59 /ru Administrator /it /f 2>&1
$run = schtasks /run /tn AlicatCap2 2>&1
Start-Sleep -Seconds 30
Write-Output 'RUNNER2_DONE'
