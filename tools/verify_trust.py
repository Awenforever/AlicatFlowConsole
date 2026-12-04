"""Check that this machine trusts the Alicat signing chain."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from installer import system  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe", default="")
    args = parser.parse_args()

    exe = Path(args.exe) if args.exe else (ROOT / "dist" / "AlicatFlowConsole"
                                           / "AlicatFlowConsole.exe")
    print("session      : %d (interactive: %s)" % (system.session_id(),
                                                    system.is_interactive()))
    if not exe.exists():
        print("executable   : missing (%s)" % exe)
        return 2

    code, output = system.run_powershell(
        "(Get-AuthenticodeSignature '%s') | ForEach-Object { "
        "'STATUS=' + $_.Status; 'SIGNER=' + $_.SignerCertificate.Subject }" % exe)
    print("signature    : " + output.replace(chr(10), " | "))

    assets = exe.parent / "_internal" / "assets"
    root = assets / "alicat-root.cer"
    leaf = assets / "alicat-codesign.cer"
    if root.exists():
        thumb = _thumb(root)
        print("root trusted : %s (%s)" % (
            system.cert_present(thumb, "Root", "CurrentUser"), thumb))
    if leaf.exists():
        thumb = _thumb(leaf)
        print("publisher    : %s (%s)" % (
            system.cert_present(thumb, "TrustedPublisher", "CurrentUser"), thumb))
    return 0 if "STATUS=Valid" in output else 1


def _thumb(cer: Path) -> str:
    _code, output = system.run_powershell(
        "Add-Type -AssemblyName System.Security | Out-Null; "
        "([System.Security.Cryptography.X509Certificates.X509Certificate2]::new('%s')).Thumbprint"
        % cer)
    return output.strip().splitlines()[-1] if output.strip() else ""


if __name__ == "__main__":
    raise SystemExit(main())