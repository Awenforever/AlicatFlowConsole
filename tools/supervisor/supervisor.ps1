# Supervisor for Alicat Manifold Vision.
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
