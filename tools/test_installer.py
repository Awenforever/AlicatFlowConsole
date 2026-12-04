"""Exercise installer/uninstaller round trips without touching the real system."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = str(ROOT / ".venv" / "Scripts" / "python.exe")
APP = ROOT / "dist" / "AlicatFlowConsole"
PAYLOAD = ROOT / "dist" / "payload.zip"
SANDBOX = ROOT / "runtime" / "installer-test"


def build_payload() -> None:
    with zipfile.ZipFile(PAYLOAD, "w", zipfile.ZIP_DEFLATED) as bundle:
        for item in sorted(APP.rglob("*")):
            if item.is_file():
                bundle.write(item, item.relative_to(APP).as_posix())
    print("payload: %.1f MB" % (PAYLOAD.stat().st_size / 1e6))


def run(args):
    completed = subprocess.run([PYTHON, "-m", "installer"] + args, cwd=ROOT,
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace")
    return completed.returncode, (completed.stdout + completed.stderr).strip()


def main() -> int:
    if not APP.is_dir():
        print("build the app first")
        return 2
    build_payload()
    if SANDBOX.exists():
        shutil.rmtree(SANDBOX)
    target = SANDBOX / "app"
    report = SANDBOX / "install.json"

    print("--- install (silent, no shortcuts/certs) ---")
    code, output = run(["--silent", "--scope", "user", "--dir", str(target),
                        "--no-shortcuts", "--no-cert", "--output", str(report)])
    print(output[-800:])
    if code != 0:
        return 1
    exe = target / "AlicatFlowConsole.exe"
    print("exe installed:", exe.exists())
    pointer = target / "data-path.txt"
    print("data pointer:", pointer.read_text(encoding="utf-8") if pointer.exists() else "missing")
    print("file count:", sum(1 for _ in target.rglob("*")))

    print("--- run the installed app self-test ---")
    selftest = target / "st.json"
    env = dict(os.environ)
    env["QT_QPA_PLATFORM"] = "offscreen"
    book = next((ROOT / "data").glob("*.xlsx"))
    completed = subprocess.run(
        [str(exe), "--self-test", "--config", str(ROOT / "config.rig.json"),
         "--excel", str(book), "--output", str(selftest)],
        capture_output=True, text=True, env=env)
    print("selftest exit:", completed.returncode)
    if selftest.exists():
        data = json.loads(selftest.read_text(encoding="utf-8"))
        print("  ok=%s online=%s conditions=%s" % (data.get("ok"), data.get("online"),
                                                   data.get("excel_conditions")))

    print("--- uninstall (silent) ---")
    code, output = run(["--uninstall", "--silent", "--dir", str(target),
                        "--output", str(SANDBOX / "uninstall.json")])
    print(output[-600:])
    print("install dir gone:", not target.exists())
    return 0 if code == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())