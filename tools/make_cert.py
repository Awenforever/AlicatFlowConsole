# Create the release signing chain: a root CA plus a code-signing leaf.
#
# The installer imports the root into the user or machine Root store and the
# leaf into Trusted Publishers, which is what turns "unknown publisher" into
# "Alicat Lab" in the UAC prompt and in Explorer.  The private key never
# leaves this checkout: signing/ is git-ignored.
#
# Run:  python tools/make_cert.py [--force]
from __future__ import annotations

import argparse
import json
import secrets
import string
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIGNING = ROOT / "signing"
CERT_DIR = ROOT / "assets"
TEMPLATE = ROOT / "tools" / "make_cert.ps1"
ROOT_SUBJECT = "CN=Alicat Lab Root CA, O=Alicat, OU=Manifold Vision, C=CN"
LEAF_SUBJECT = "CN=Alicat Lab, O=Alicat, OU=Manifold Vision, C=CN"


def run_powershell(script: Path) -> str:
    completed = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if completed.returncode != 0:
        raise SystemExit("powershell failed: " + (completed.stderr or completed.stdout)[-900:])
    return completed.stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="replace an existing chain")
    args = parser.parse_args()

    SIGNING.mkdir(exist_ok=True)
    pfx = SIGNING / "alicat-codesign.pfx"
    root_cer = CERT_DIR / "alicat-root.cer"
    leaf_cer = CERT_DIR / "alicat-codesign.cer"
    meta = SIGNING / "cert.json"
    if pfx.exists() and root_cer.exists() and not args.force:
        data = json.loads(meta.read_text(encoding="utf-8")) if meta.exists() else {}
        print("signing chain already exists: " + data.get("Thumbprint", "unknown"))
        print("root: " + str(root_cer))
        print("leaf: " + str(leaf_cer))
        return 0

    password = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(24))
    (SIGNING / "pfx-password.txt").write_text(password, encoding="utf-8")

    rendered = (TEMPLATE.read_text(encoding="utf-8")
                .replace("__ROOT_SUBJECT__", ROOT_SUBJECT)
                .replace("__LEAF_SUBJECT__", LEAF_SUBJECT)
                .replace("__PASSWORD__", password)
                .replace("__PFX__", str(pfx))
                .replace("__ROOT_CER__", str(root_cer))
                .replace("__LEAF_CER__", str(leaf_cer)))
    runner = SIGNING / "make-cert.ps1"
    runner.write_text(rendered, encoding="utf-8-sig")

    output = run_powershell(runner)
    info = json.loads(output.splitlines()[-1])
    meta.write_text(json.dumps(info, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    print("created signing chain")
    print("  root  %s  %s" % (info["RootThumbprint"], info["RootSubject"]))
    print("  leaf  %s  %s" % (info["Thumbprint"], info["Subject"]))
    print("  valid until %s" % info["NotAfter"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())