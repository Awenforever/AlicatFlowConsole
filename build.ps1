$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    throw "Missing .venv. Create it and install requirements.txt first."
}
$env:PYTHONIOENCODING = "utf-8"
# Collect every module of our own package: the window is imported lazily
# inside main(), and one analysis pass produced a dist without the ui
# package (the exe then died with ModuleNotFoundError on start).
# The spec file owns datas/excludes/icon: it trims the unused font weights
# and keeps PIL/numpy out of the bundle.  Passing flags on the command line
# silently ignored all of that (the spec was dead code for months).
# Refresh the subset faces when fontTools is around.  Without it the build
# still works from the committed subset; the spec falls back to the full
# faces only when neither exists.
& ".venv\Scripts\python.exe" -c "import fontTools" 2>$null
if ($LASTEXITCODE -eq 0) {
    & ".venv\Scripts\python.exe" tools\subset_fonts.py
    if ($LASTEXITCODE -ne 0) { throw "Font subsetting failed" }
} else {
    Write-Host "fontTools not installed; using the committed subset faces"
}

& ".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean "AlicatFlowConsole.spec"
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$dist = Join-Path $PSScriptRoot "dist\AlicatFlowConsole"
New-Item -ItemType Directory -Force -Path (Join-Path $dist "docs") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $dist "data") | Out-Null
Copy-Item "README.md" $dist -Force
Copy-Item "THIRD_PARTY_NOTICES.md" $dist -Force
Copy-Item "*.cmd" $dist -Force
Copy-Item "config.example.json" $dist -Force
Copy-Item "config.flat.example.json" $dist -Force
Copy-Item "docs\*.md" (Join-Path $dist "docs") -Force
Copy-Item "data\*.xlsx" (Join-Path $dist "data") -Force

# Optional code signing. A trusted signature requires a real code-signing
# certificate and its private key; a self-signed certificate is not trusted by
# Windows SmartScreen and is not used here.
$signCert = $env:ALICAT_SIGN_CERT
$signThumb = $env:ALICAT_SIGN_THUMBPRINT
if ($signCert -or $signThumb) {
    $signtool = (Get-Command signtool.exe -ErrorAction SilentlyContinue).Source
    if (-not $signtool) {
        $kits = "${env:ProgramFiles(x86)}\Windows Kits\10\bin"
        if (Test-Path $kits) {
            $candidate = Get-ChildItem $kits -Filter signtool.exe -Recurse -ErrorAction SilentlyContinue |
                Where-Object { $_.FullName -match '\\x64\\' } |
                Sort-Object FullName | Select-Object -Last 1
            if ($candidate) { $signtool = $candidate.FullName }
        }
    }
    if (-not $signtool) {
        throw "signtool.exe not found. Install the Windows SDK or add signtool to PATH."
    }
    $exe = Join-Path $dist "AlicatFlowConsole.exe"
    $signArgs = @("sign", "/fd", "SHA256", "/td", "SHA256",
                  "/tr", "http://timestamp.digicert.com")
    if ($signCert) {
        if (-not (Test-Path $signCert)) { throw "ALICAT_SIGN_CERT does not exist: $signCert" }
        $signArgs += @("/f", $signCert)
        if ($env:ALICAT_SIGN_PASSWORD) {
            $signArgs += @("/p", $env:ALICAT_SIGN_PASSWORD)
        }
    } else {
        $signArgs += @("/sha1", $signThumb)
    }
    $signArgs += $exe
    & $signtool @signArgs
    if ($LASTEXITCODE -ne 0) { throw "signtool failed with exit code $LASTEXITCODE" }
    $signature = Get-AuthenticodeSignature $exe
    if ($signature.Status -ne "Valid") {
        throw "Signature verification failed: $($signature.Status) / $($signature.StatusMessage)"
    }
    Write-Output "signed: $($signature.SignerCertificate.Subject)"
}

# The version lives in alicat_console/__init__.py; reading it here keeps
# the archive name from drifting behind the app (it was stuck at 0.3.0).
$versionLine = Select-String -Path (Join-Path $PSScriptRoot "alicat_console\__init__.py") -Pattern "__version__" | Select-Object -First 1
$appVersion = ($versionLine.Line -split "=")[1].Trim().Trim('"')
$zip = Join-Path $PSScriptRoot ("dist\AlicatFlowConsole-v" + $appVersion + "-win64.zip")
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path $dist -DestinationPath $zip -CompressionLevel Optimal
# PyInstaller also leaves a bootstrap exe in the intermediate build tree.  It
# has no _internal payload and is not runnable; remove it so it cannot be
# mistaken for the shipped app.
$intermediateExe = Join-Path $PSScriptRoot "build\AlicatFlowConsole\AlicatFlowConsole.exe"
if (Test-Path $intermediateExe) { Remove-Item $intermediateExe -Force }
# A downloaded zip (or a pip cache) can carry the Mark-of-the-Web, and
# Windows then shows "publisher could not be verified" on every launch.
# Strip it from what we just produced so the operator never sees it.
Get-ChildItem -LiteralPath $dist -Recurse -File -ErrorAction SilentlyContinue | Unblock-File
if (Test-Path $zip) { Unblock-File -LiteralPath $zip }

Write-Output "built: $dist"
Write-Output "zip:   $zip"
Write-Output "run:   $dist\AlicatFlowConsole.exe"
