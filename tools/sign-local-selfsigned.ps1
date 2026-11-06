# LOCAL TEST SIGNING ONLY.
#
# Creates a private CA + code-signing leaf with OpenSSL, trusts the CA in the
# CURRENT USER Root store, signs AlicatFlowConsole.exe, and rebuilds the ZIP.
# This makes the signature "Valid" on this Windows account only.  It does not
# make the publisher globally trusted and does not guarantee SmartScreen will
# suppress its warning.  For distribution use an OV/EV certificate or Azure
# Trusted Signing.
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root "dist\AlicatFlowConsole"
$exe = Join-Path $dist "AlicatFlowConsole.exe"
$zip = Join-Path $root "dist\AlicatFlowConsole-v0.3.0-win64.zip"
if (-not (Test-Path $exe)) { throw "Build the app first: $exe" }
$openssl = (Get-Command openssl.exe -ErrorAction SilentlyContinue).Source
if (-not $openssl) { throw "openssl.exe not found" }

$tmp = Join-Path $env:TEMP ("alicat-codesign-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
try {
    $caKey = Join-Path $tmp "ca.key"
    $caPem = Join-Path $tmp "ca.pem"
    $caCer = Join-Path $tmp "ca.cer"
    $leafKey = Join-Path $tmp "leaf.key"
    $leafCsr = Join-Path $tmp "leaf.csr"
    $leafPem = Join-Path $tmp "leaf.pem"
    $leafCer = Join-Path $tmp "leaf.cer"
    $leafPfx = Join-Path $tmp "leaf.pfx"
    $ext = Join-Path $tmp "leaf.ext"
    $pass = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")

    & $openssl req -x509 -newkey rsa:3072 -nodes -keyout $caKey -out $caPem -days 3650 -subj "/CN=Alicat Flow Console Local Test CA" -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" 2>$null
    if ($LASTEXITCODE -ne 0) { throw "CA creation failed" }
    & $openssl req -newkey rsa:3072 -nodes -keyout $leafKey -out $leafCsr -subj "/CN=Alicat Flow Console Local Test" 2>$null
    if ($LASTEXITCODE -ne 0) { throw "leaf CSR failed" }
    Set-Content -Path $ext -Encoding ascii -Value @(
        "basicConstraints=critical,CA:FALSE",
        "keyUsage=critical,digitalSignature",
        "extendedKeyUsage=critical,codeSigning",
        "subjectKeyIdentifier=hash",
        "authorityKeyIdentifier=keyid,issuer"
    )
    & $openssl x509 -req -in $leafCsr -CA $caPem -CAkey $caKey -CAcreateserial -out $leafPem -days 1825 -sha256 -extfile $ext 2>$null
    if ($LASTEXITCODE -ne 0) { throw "leaf signing failed" }
    & $openssl pkcs12 -export -out $leafPfx -inkey $leafKey -in $leafPem -certfile $caPem -passout "pass:$pass" 2>$null
    if ($LASTEXITCODE -ne 0) { throw "PFX creation failed" }
    & $openssl x509 -in $caPem -outform DER -out $caCer 2>$null
    & $openssl x509 -in $leafPem -outform DER -out $leafCer 2>$null

    $caCert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($caCer)
    $rootStore = New-Object System.Security.Cryptography.X509Certificates.X509Store("Root", "CurrentUser")
    $rootStore.Open([System.Security.Cryptography.X509Certificates.OpenFlags]::ReadWrite)
    $rootStore.Add($caCert)
    $rootStore.Close()
    $leafCert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2($leafCer)
    $pubStore = New-Object System.Security.Cryptography.X509Certificates.X509Store("TrustedPublisher", "CurrentUser")
    $pubStore.Open([System.Security.Cryptography.X509Certificates.OpenFlags]::ReadWrite)
    $pubStore.Add($leafCert)
    $pubStore.Close()

    $cert = New-Object System.Security.Cryptography.X509Certificates.X509Certificate2(
        $leafPfx, $pass,
        [System.Security.Cryptography.X509Certificates.X509KeyStorageFlags]::Exportable
    )
    if ($env:ALICAT_SIGN_TIMESTAMP -eq "1") {
        try {
            $sig = Set-AuthenticodeSignature -FilePath $exe -Certificate $cert -HashAlgorithm SHA256 -TimestampServer "http://timestamp.digicert.com"
            if ($sig.Status -ne "Valid") { throw $sig.StatusMessage }
        } catch {
            Write-Output "timestamped signing unavailable; signing without timestamp"
            $sig = Set-AuthenticodeSignature -FilePath $exe -Certificate $cert -HashAlgorithm SHA256
        }
    } else {
        # Local test signing is intentionally offline: the public timestamp
        # service can stall without an explicit timeout on some networks.
        $sig = Set-AuthenticodeSignature -FilePath $exe -Certificate $cert -HashAlgorithm SHA256
    }
    if ($sig.Status -ne "Valid") {
        throw "signature verification failed: $($sig.Status): $($sig.StatusMessage)"
    }
    $v = Get-AuthenticodeSignature $exe
    Write-Output "signature: $($v.Status)"
    Write-Output "signer: $($v.SignerCertificate.Subject)"
    Write-Output "thumbprint: $($v.SignerCertificate.Thumbprint)"

    if (Test-Path $zip) { Remove-Item $zip -Force }
    Compress-Archive -Path $dist -DestinationPath $zip -CompressionLevel Optimal
    Write-Output "signed zip: $zip"
} finally {
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
