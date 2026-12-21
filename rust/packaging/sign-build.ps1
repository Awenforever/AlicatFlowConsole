# Sign the staged Rust executables with the project code-signing certificate.
#
# Rust counterpart of tools/sign_build.ps1 for the layout produced by build-release.ps1:
#   dist\AlicatFlowConsole\AlicatFlowConsole.exe          (inside the payload)
#   dist\AlicatFlowConsole\AlicatFlowConsole-uninstall.exe (inside the payload)
#   dist\installer\setup.exe
# build-release.ps1 calls this after copying the app + uninstaller (before --pack-payload, so the
# payload carries signed binaries) and again for setup.exe. The signing material is git-ignored
# (signing/alicat-codesign.pfx + signing/pfx-password.txt, copied from the main checkout or set
# through ALICAT_SIGN_PFX / ALICAT_SIGN_PASSWORD); without it the script prints a note and exits 0
# so an unsigned build still works, exactly like tools/sign_build.ps1.
#
# The certificate is the project's local code-signing leaf (CN=Alicat Lab, O=Alicat, OU=Manifold
# Vision, C=CN; issuer CN=Alicat Lab Root CA; thumbprint ACA01F1160A258B90AC878F2863919796AA3C390)
# whose public halves ship as assets\alicat-codesign.cer / assets\alicat-root.cer; the installer's
# certificate step imports the root so the signature validates on the target machine.
param(
    [string]$Repo = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [string]$Dist = "",
    [string[]]$Paths = @(),
    [switch]$Offline
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security | Out-Null
if (-not $Dist) { $Dist = Join-Path (Split-Path -Parent $PSScriptRoot) 'dist' }
$pfx = $env:ALICAT_SIGN_PFX
$password = $env:ALICAT_SIGN_PASSWORD
if (-not $pfx) {
    $pfx = Join-Path $Repo 'signing\alicat-codesign.pfx'
    $passwordFile = Join-Path $Repo 'signing\pfx-password.txt'
    if ((Test-Path -LiteralPath $pfx) -and (Test-Path -LiteralPath $passwordFile)) {
        $password = (Get-Content -LiteralPath $passwordFile -Raw).Trim()
    }
}
if (-not $pfx -or -not (Test-Path -LiteralPath $pfx)) {
    Write-Host 'no signing material - skipping signature'
    exit 0
}
$flags = [System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::EphemeralKeySet
$cert = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new($pfx, $password, $flags)
if (-not $Paths -or $Paths.Count -eq 0) {
    $Paths = @(
        (Join-Path $Dist 'AlicatFlowConsole\AlicatFlowConsole.exe'),
        (Join-Path $Dist 'AlicatFlowConsole\AlicatFlowConsole-uninstall.exe'),
        (Join-Path $Dist 'installer\setup.exe')
    )
    $extra = Join-Path $Dist 'installer'
    if (Test-Path -LiteralPath $extra) {
        $Paths += @(Get-ChildItem -LiteralPath $extra -Filter '*.exe' | Select-Object -ExpandProperty FullName)
    }
}
$signed = 0
$failed = 0
foreach ($path in $Paths) {
    if (-not (Test-Path -LiteralPath $path)) { continue }
    $existing = Get-AuthenticodeSignature -LiteralPath $path
    if ($existing.SignerCertificate -and $existing.SignerCertificate.Thumbprint -eq $cert.Thumbprint) {
        Write-Host ('already signed: ' + (Split-Path -Leaf $path) + ' [' + $existing.Status + ']')
        continue
    }
    $sig = $null
    if (-not $Offline) {
        try {
            $sig = Set-AuthenticodeSignature -LiteralPath $path -Certificate $cert -HashAlgorithm SHA256 -TimestampServer 'http://timestamp.digicert.com' -ErrorAction Stop
        } catch { $sig = $null }
    }
    if ($null -eq $sig) {
        $sig = Set-AuthenticodeSignature -LiteralPath $path -Certificate $cert -HashAlgorithm SHA256 -ErrorAction Stop
    }
    # Re-read the result: the object returned by Set-AuthenticodeSignature can be evaluated before the
    # tag is final (it once reported UnknownError for a file whose signature verifies as Valid).
    $final = Get-AuthenticodeSignature -LiteralPath $path
    $ts = if ($final.TimeStamperCertificate) { 'timestamps=' + $final.TimeStamperCertificate.Subject } else { 'timestamps=none' }
    Write-Host ('signed: ' + (Split-Path -Leaf $path) + ' [' + $final.Status + '] ' + $ts)
    if ($final.Status -ne 'Valid') { $failed++; Write-Host ('  status message: ' + $final.StatusMessage) }
    $signed++
}
Write-Host ('signed ' + $signed + ' file(s) with ' + $cert.Subject + ' (thumbprint ' + $cert.Thumbprint + '), not-valid=' + $failed)
if ($failed -gt 0) { exit 2 }
exit 0
