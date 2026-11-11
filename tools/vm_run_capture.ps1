$ErrorActionPreference = 'Continue'
$inner = 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\alicat-test\vm_capture.ps1 -Seconds 9 -Fps 30 -Mode demo -SkipExtract > C:\alicat-test\out.txt 2>&1'
$tr = 'cmd /c "' + $inner + '"'
schtasks /delete /tn AlicatCap /f 2>&1 | Out-Null
$create = schtasks /create /tn AlicatCap /tr $tr /sc once /st 23:59 /ru Administrator /it /f 2>&1
Set-Content -Path 'C:\alicat-test\runner.log' -Value ($create -join ' ') -Encoding ASCII
$run = schtasks /run /tn AlicatCap 2>&1
Add-Content -Path 'C:\alicat-test\runner.log' -Value ($run -join ' ') -Encoding ASCII
Start-Sleep -Seconds 26
$q = schtasks /query /tn AlicatCap /fo LIST /v 2>&1
$joined = $q -join [Environment]::NewLine
Add-Content -Path 'C:\alicat-test\runner.log' -Value $joined -Encoding ASCII
Write-Output 'RUNNER_DONE'
