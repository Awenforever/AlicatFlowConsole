# Stage the Rust build into an installer-ready layout (Rust replacement for the payload part of
# tools/build_installer.py; PyInstaller packaging of setup.exe itself is not needed because
# setup.exe / uninstaller.exe are already native Rust binaries).
param(
    [string]$Profile = "release",
    [switch]$SkipBuild,
    [string]$OutputDir = ""
)
$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$rustDir = Split-Path -Parent $scriptDir
$wt = Split-Path -Parent $rustDir
if (-not $OutputDir) { $OutputDir = Join-Path $rustDir "dist" }
$targetDir = Join-Path $rustDir ("target\" + $Profile)
$cargo = Join-Path $env:USERPROFILE ".cargo\bin\cargo.exe"
$cargoProfile = if ($Profile -eq "debug") { "dev" } else { $Profile }
if (-not $SkipBuild) {
    Push-Location $rustDir
    try {
        & $cargo build --profile $cargoProfile -p alicat-app --bin AlicatFlowConsole
        if ($LASTEXITCODE -ne 0) { throw "cargo build alicat-app failed ($LASTEXITCODE)" }
        & $cargo build --profile $cargoProfile -p alicat-setup
        if ($LASTEXITCODE -ne 0) { throw "cargo build alicat-setup failed ($LASTEXITCODE)" }
    } finally { Pop-Location }
}
$appDir = Join-Path $OutputDir "AlicatFlowConsole"
$installerDir = Join-Path $OutputDir "installer"
New-Item -ItemType Directory -Force -Path $appDir | Out-Null
New-Item -ItemType Directory -Force -Path $installerDir | Out-Null
$appExe = Join-Path $targetDir "AlicatFlowConsole.exe"
$uninstallerExe = Join-Path $targetDir "uninstaller.exe"
$setupExe = Join-Path $targetDir "setup.exe"
foreach ($exe in @($appExe, $uninstallerExe, $setupExe)) {
    if (-not (Test-Path -LiteralPath $exe)) { throw "missing build output: $exe (run without -SkipBuild or build profile $Profile first)" }
}
Copy-Item -LiteralPath $appExe -Destination (Join-Path $appDir "AlicatFlowConsole.exe") -Force
Copy-Item -LiteralPath $uninstallerExe -Destination (Join-Path $appDir "AlicatFlowConsole-uninstall.exe") -Force
$cfg = Join-Path $wt "config.example.json"
if (Test-Path -LiteralPath $cfg) { Copy-Item -LiteralPath $cfg -Destination (Join-Path $appDir "config.example.json") -Force }
$payload = Join-Path $OutputDir "payload.zip"
if (Test-Path -LiteralPath $payload) { Remove-Item -LiteralPath $payload -Force }
& $setupExe --pack-payload $appDir --output $payload
if ($LASTEXITCODE -ne 0) { throw "payload packing failed ($LASTEXITCODE)" }
Copy-Item -LiteralPath $setupExe -Destination (Join-Path $installerDir "setup.exe") -Force
Copy-Item -LiteralPath $payload -Destination (Join-Path $installerDir "payload.zip") -Force
Write-Host ("staged app:      " + $appDir)
Write-Host ("installer files: " + $installerDir + "\setup.exe + payload.zip")
