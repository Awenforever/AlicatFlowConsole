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
# Optional Authenticode signing of the payload binaries (Rust counterpart of tools/sign_build.ps1).
# sign-build.ps1 prints a note and exits 0 when the git-ignored signing\alicat-codesign.pfx is
# absent, so an unsigned build still works; when present the payload carries signed exes.
$signScript = Join-Path $scriptDir 'sign-build.ps1'
if (Test-Path -LiteralPath $signScript) {
    & $signScript -Repo $wt -Dist $OutputDir -Paths @((Join-Path $appDir 'AlicatFlowConsole.exe'), (Join-Path $appDir 'AlicatFlowConsole-uninstall.exe'))
    if ($LASTEXITCODE -ne 0) { throw "signing the payload binaries failed ($LASTEXITCODE)" }
}
$cfg = Join-Path $wt "config.example.json"
if (Test-Path -LiteralPath $cfg) { Copy-Item -LiteralPath $cfg -Destination (Join-Path $appDir "config.example.json") -Force }
# certificates + icon from the repository assets (the installer looks for the two .cer files under _internal\assets)
$assetDir = Join-Path $wt "assets"
if (Test-Path -LiteralPath $assetDir) {
    $internalAssets = Join-Path $appDir "_internal\assets"
    foreach ($name in @("alicat-root.cer", "alicat-codesign.cer")) {
        $src = Join-Path $assetDir $name
        if (Test-Path -LiteralPath $src) {
            New-Item -ItemType Directory -Force -Path $internalAssets | Out-Null
            Copy-Item -LiteralPath $src -Destination (Join-Path $internalAssets $name) -Force
        }
    }
    $ico = Join-Path $assetDir "alicat.ico"
    if (Test-Path -LiteralPath $ico) { Copy-Item -LiteralPath $ico -Destination (Join-Path $installerDir "alicat.ico") -Force }
}
$payload = Join-Path $OutputDir "payload.zip"
if (Test-Path -LiteralPath $payload) { Remove-Item -LiteralPath $payload -Force }
# Release setup.exe is a windowed (GUI-subsystem) binary: plain & invocation returns before it
# finishes, so the pack step has to be waited on explicitly and its exit code read from the process.
# (Start-Process is avoided here: Windows PowerShell 5.1 throws on hosts whose environment carries
# both NO_PROXY and no_proxy. ProcessStartInfo with UseShellExecute=$false waits for GUI-subsystem
# binaries and exposes the real exit code.)
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $setupExe
$psi.Arguments = '--pack-payload "' + $appDir + '" --output "' + $payload + '"'
$psi.UseShellExecute = $false
$pack = [System.Diagnostics.Process]::Start($psi)
$pack.WaitForExit()
if ($pack.ExitCode -ne 0) { throw "payload packing failed ($($pack.ExitCode))" }
if (-not (Test-Path -LiteralPath $payload)) { throw "payload packing produced no archive: $payload" }
Copy-Item -LiteralPath $setupExe -Destination (Join-Path $installerDir "setup.exe") -Force
# Sign setup.exe after it was copied into the installer folder (the payload was packed above, so
# the archive already holds the signed app + uninstaller).
if (Test-Path -LiteralPath $signScript) {
    & $signScript -Repo $wt -Dist $OutputDir -Paths @((Join-Path $installerDir 'setup.exe'))
    if ($LASTEXITCODE -ne 0) { throw "signing setup.exe failed ($LASTEXITCODE)" }
}
Copy-Item -LiteralPath $payload -Destination (Join-Path $installerDir "payload.zip") -Force
Write-Host ("staged app:      " + $appDir)
Write-Host ("installer files: " + $installerDir + "\setup.exe + payload.zip")
