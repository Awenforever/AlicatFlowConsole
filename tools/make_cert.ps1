# Build a two-tier signing chain entirely in managed code.  A self-signed
# leaf is rejected by WinVerifyTrust with "basic constraint extension has not
# been observed", so this creates a real root CA plus a code-signing leaf:
#
#   Alicat Lab Root CA  (CA=true, critical)  -> imported into Root
#        |
#        +-- Alicat Lab Code Signing (EKU 1.3.6.1.5.5.7.3.3) -> signs the exe
#
# New-SelfSignedCertificate is avoided on purpose: its CX509Enrollment path
# needs write access to the CNG key store that some hosts deny (NTE_PERM).
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security | Out-Null

function New-Certificate($subject, $issuerCert, $issuerKey, $isCa) {
    $rsa = [System.Security.Cryptography.RSA]::Create(3072)
    $request = [System.Security.Cryptography.X509Certificates.CertificateRequest]::new(
        $subject,
        $rsa,
        [System.Security.Cryptography.HashAlgorithmName]::SHA256,
        [System.Security.Cryptography.RSASignaturePadding]::Pkcs1)

    $basic = [System.Security.Cryptography.X509Certificates.X509BasicConstraintsExtension]::new($isCa, $false, 0, $true)
    $request.CertificateExtensions.Add($basic) | Out-Null

    $flags = [System.Security.Cryptography.X509Certificates.X509KeyUsageFlags]::DigitalSignature
    if ($isCa) {
        $flags = $flags -bor [System.Security.Cryptography.X509Certificates.X509KeyUsageFlags]::KeyCertSign -bor [System.Security.Cryptography.X509Certificates.X509KeyUsageFlags]::CrlSign
    }
    $usage = [System.Security.Cryptography.X509Certificates.X509KeyUsageExtension]::new($flags, $true)
    $request.CertificateExtensions.Add($usage) | Out-Null

    # Only the leaf declares an EKU.  A root that names an EKU restricts every
    # certificate below it: with Server Authentication on the root, Windows
    # rejected the leaf's code signature with CERT_E_WRONG_USAGE.
    if (-not $isCa) {
        $eku = [System.Security.Cryptography.OidCollection]::new()
        $eku.Add([System.Security.Cryptography.Oid]::new('1.3.6.1.5.5.7.3.3', 'Code Signing')) | Out-Null
        $request.CertificateExtensions.Add([System.Security.Cryptography.X509Certificates.X509EnhancedKeyUsageExtension]::new($eku, $false)) | Out-Null
    }
    $request.CertificateExtensions.Add([System.Security.Cryptography.X509Certificates.X509SubjectKeyIdentifierExtension]::new($request.PublicKey, $false)) | Out-Null

    if ($null -eq $issuerCert) {
        $cert = $request.CreateSelfSigned((Get-Date).AddDays(-1), (Get-Date).AddYears(10))
    } else {
        $serial = [byte[]](1..16 | ForEach-Object { Get-Random -Maximum 256 })
        $cert = $request.Create($issuerCert, (Get-Date).AddDays(-1), (Get-Date).AddYears(5), $serial)
        $cert = [System.Security.Cryptography.X509Certificates.RSACertificateExtensions]::CopyWithPrivateKey($cert, $rsa)
    }
    return @{ Cert = $cert; Rsa = $rsa }
}

$rootResult = New-Certificate '__ROOT_SUBJECT__' $null $null $true
$rootCert = $rootResult.Cert
$leafResult = New-Certificate '__LEAF_SUBJECT__' $rootCert $rootResult.Rsa $false
$leafCert = $leafResult.Cert

[System.IO.File]::WriteAllBytes('__ROOT_CER__', $rootCert.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Cert))
[System.IO.File]::WriteAllBytes('__LEAF_CER__', $leafCert.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Cert))
[System.IO.File]::WriteAllBytes('__PFX__', $leafCert.Export([System.Security.Cryptography.X509Certificates.X509ContentType]::Pfx, '__PASSWORD__'))

[pscustomobject]@{
    Thumbprint = $leafCert.Thumbprint
    RootThumbprint = $rootCert.Thumbprint
    Subject = $leafCert.Subject
    RootSubject = $rootCert.Subject
    NotAfter = $leafCert.NotAfter.ToString('yyyy-MM-dd')
} | ConvertTo-Json -Compress