# Sign every shipped executable with the project certificate.
#
# Windows shows "unknown publisher" for unsigned binaries even when no
# Mark-of-the-Web is present.  Signing here lets the installer import the
# matching root certificate so the operator sees "Alicat Lab" instead.
param(
    [string]$Repo = (Split-Path -Parent $PSScriptRoot)
)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security | Out-Null

$pfx = Join-Path $Repo 'signing\alicat-codesign.pfx'
$passwordFile = Join-Path $Repo 'signing\pfx-password.txt'
if (-not (Test-Path -LiteralPath $pfx)) {
    Write-Host 'no signing material - skipping signature'
    exit 0
}

$password = (Get-Content -LiteralPath $passwordFile -Raw).Trim()
$flags = [System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::EphemeralKeySet
$cert = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new($pfx, $password, $flags)

$targets = @(
    (Join-Path $Repo 'dist\AlicatFlowConsole\AlicatFlowConsole.exe'),
    (Join-Path $Repo 'dist\AlicatFlowConsole\AlicatFlowConsole-uninstall.exe')
)
$installerDir = Join-Path $Repo 'dist\installer'
if (Test-Path -LiteralPath $installerDir) {
    $targets += @(Get-ChildItem -LiteralPath $installerDir -Filter '*.exe' | Select-Object -ExpandProperty FullName)
}

$signed = 0
foreach ($path in $targets) {
    if (-not (Test-Path -LiteralPath $path)) { continue }
    $existing = Get-AuthenticodeSignature -LiteralPath $path
    if ($existing.SignerCertificate -and $existing.SignerCertificate.Thumbprint -eq $cert.Thumbprint) {
        Write-Host ('already signed: ' + (Split-Path -Leaf $path))
        continue
    }
    try {
        $sig = Set-AuthenticodeSignature -LiteralPath $path -Certificate $cert -HashAlgorithm SHA256 -TimestampServer 'http://timestamp.digicert.com' -ErrorAction Stop
    } catch {
        $sig = Set-AuthenticodeSignature -LiteralPath $path -Certificate $cert -HashAlgorithm SHA256 -ErrorAction Stop
    }
    Write-Host ('signed: ' + (Split-Path -Leaf $path) + ' [' + $sig.Status + ']')
    $signed++
}
Write-Host ('signed ' + $signed + ' file(s) with ' + $cert.Subject)