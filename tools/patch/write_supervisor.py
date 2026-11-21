
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
out = ROOT / 'tools' / 'supervisor'
out.mkdir(parents=True, exist_ok=True)

script = r'''# Supervisor for Alicat Manifold Vision.
#
# Task Scheduler runs this every minute (or as a loop).  The UI touches
# <data>\heartbeat every 200 ms; when that file goes quiet the process is
# either frozen or gone and the operator is staring at a dead console in the
# middle of an experiment.  This script kills the app's own tree and restarts.
#
# Safety: it only touches AlicatFlowConsole processes, and -DryRun prints what
# it would do without touching anything.

param(
    [string]$Root = "C:\Users\king_\AppData\Local\AlicatFlowConsole",
    [string]$Exe = "",
    [int]$HeartbeatTimeoutSeconds = 10,
    [switch]$Once,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$data = Join-Path $Root "AlicatFlowConsole-data"
$heartbeat = Join-Path $data "heartbeat"
$log = Join-Path $data "supervisor.log"

function Write-SupLog([string]$Message) {
    $line = "{0} {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $Message
    Add-Content -LiteralPath $log -Value $line -Encoding UTF8
}

function Get-AppProcesses {
    Get-CimInstance Win32_Process -Filter "Name like 'AlicatFlowConsole%'" -ErrorAction SilentlyContinue
}

function Get-HeartbeatAge {
    if (-not (Test-Path -LiteralPath $heartbeat)) { return [double]::PositiveInfinity }
    $stamp = (Get-Item -LiteralPath $heartbeat).LastWriteTime
    return ((Get-Date) - $stamp).TotalSeconds
}

function Start-App {
    if ($DryRun) { Write-SupLog "dry-run: would start $Exe"; return }
    Start-Process -FilePath $Exe -WorkingDirectory (Split-Path -Parent $Exe) | Out-Null
    Write-SupLog "started $Exe"
}

do {
    $procs = @(Get-AppProcesses)
    $age = Get-HeartbeatAge
    if ($procs.Count -eq 0) {
        Write-SupLog ("no process; heartbeat age {0:N0}s" -f $age)
        Start-App
    }
    elseif ($age -gt $HeartbeatTimeoutSeconds) {
        Write-SupLog ("frozen for {0:N0}s (pid {1}); killing tree" -f $age, $procs[0].ProcessId)
        if (-not $DryRun) {
            taskkill /PID $procs[0].ProcessId /T /F 2>&1 | Out-Null
            Start-Sleep -Seconds 2
        }
        Start-App
    }
    if ($Once) { break }
    Start-Sleep -Seconds 30
} while ($true)
'''

(out / 'supervisor.ps1').write_text(script, encoding='utf-8')

task = r'''<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Alicat Manifold Vision supervisor</Description></RegistrationInfo>
  <Triggers>
    <CalendarTrigger><StartBoundary>2026-11-21T00:00:00</StartBoundary><Repetition><Interval>PT1M</Interval><Duration>PT0S</Duration><StopAtDurationEnd>false</StopAtDurationEnd></Repetition><Enabled>true</Enabled></CalendarTrigger>
    <LogonTrigger><Enabled>true</Enabled></LogonTrigger>
  </Triggers>
  <Principals><Principal id="Author"><UserId>DESKTOP-VILQ6F0\lc</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><AllowHardTerminate>true</AllowHardTerminate><StartWhenAvailable>true</StartWhenAvailable><RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable><IdleSettings><StopOnIdleEnd>false</StopOnIdleEnd><RestartOnIdle>false</RestartOnIdle></IdleSettings><AllowStartOnDemand>true</AllowStartOnDemand><Enabled>true</Enabled><Hidden>false</Hidden><RunOnlyIfIdle>false</RunOnlyIfIdle><WakeToRun>false</WakeToRun><ExecutionTimeLimit>PT5M</ExecutionTimeLimit><Priority>7</Priority></Settings>
  <Actions Context="Author"><Exec><Command>powershell.exe</Command><Arguments>-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\Users\lc\AlicatRig\AlicatFlowConsole\tools\supervisor\supervisor.ps1" -Root "C:\Users\lc\AlicatRig\AlicatFlowConsole" -Exe "C:\Users\lc\AlicatRig\AlicatFlowConsole\AlicatFlowConsole.exe" -Once</Arguments></Exec></Actions>
</Task>
'''
(out / 'supervisor-task.xml').write_text(task, encoding='utf-8')
print('supervisor written', (out / 'supervisor.ps1').stat().st_size)
