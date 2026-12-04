"""Build setup.exe and uninstall.exe from a finished application tree.

Order matters:

  1. uninstall.exe is built first and copied into the application tree, because
     the installer copies it out of the payload;
  2. the tree is zipped once into payload.zip;
  3. setup.exe embeds payload.zip and opens the wizard.

Outputs land in dist/installer/.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
APP = DIST / "AlicatFlowConsole"
OUT = DIST / "installer"
BUILD = ROOT / "build-installer"
PYTHON = str(ROOT / ".venv" / "Scripts" / "python.exe")
UNINSTALLER = APP / "AlicatFlowConsole-uninstall.exe"


def app_version() -> str:
    for line in (ROOT / "alicat_console" / "__init__.py").read_text(encoding="utf-8").splitlines():
        if line.startswith("__version__"):
            return line.split("=")[1].strip().strip('"').strip("'")
    raise SystemExit("no __version__")


def run(cmd: list[str], **kwargs) -> None:
    completed = subprocess.run(cmd, cwd=ROOT, **kwargs)
    if completed.returncode != 0:
        raise SystemExit("command failed: %s" % " ".join(cmd))


def build_uninstaller() -> Path:
    entry = BUILD / "uninstall_entry.py"
    entry.write_text(chr(10).join([
        "import sys",
        "from pathlib import Path",
        "sys.path.insert(0, str(Path(__file__).resolve().parent))".replace("parent", "parents[2]"),
        "from installer.uninstall_main import main",
        "sys.exit(main())",
    ]) + chr(10), encoding="utf-8")
    spec = BUILD / "uninstall.spec"
    spec.write_text(chr(10).join([
        "# -*- mode: python ; coding: utf-8 -*-",
        "a = Analysis([r'%s'], pathex=[r'%s'], binaries=[], datas=[]," % (entry, ROOT),
        "               hiddenimports=[], hookspath=[], hooksconfig={},",
        "               runtime_hooks=[], excludes=['PIL','numpy','scipy','matplotlib',",
        "                        'pandas','tkinter','pytest','PySide6','shiboken6'],",
        "               noarchive=False, optimize=0)",
        "pyz = PYZ(a.pure)",
        "exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='AlicatFlowConsole-uninstall',",
        "          debug=False, bootloader_ignore_signals=False, strip=False, upx=True,",
        "          console=False, disable_windowed_traceback=False, argv_emulation=False,",
        "          target_arch=None, codesign_identity=None, entitlements_file=None,",
        "          icon=[r'%s'])" % (ROOT / "assets" / "alicat.ico"),
        "",
    ]), encoding="utf-8")
    run([PYTHON, "-m", "PyInstaller", "--noconfirm", "--clean",
         "--distpath", str(BUILD / "uninstall-dist"),
         "--workpath", str(BUILD / "uninstall-work"), str(spec)])
    produced = BUILD / "uninstall-dist" / "AlicatFlowConsole-uninstall.exe"
    shutil.copy2(produced, UNINSTALLER)
    return UNINSTALLER


def build_payload() -> Path:
    payload = DIST / "payload.zip"
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for item in sorted(APP.rglob("*")):
            if item.is_file():
                bundle.write(item, item.relative_to(APP).as_posix())
    return payload


def build_setup(version: str, payload: Path) -> Path:
    version_file = BUILD / "VERSION.txt"
    version_file.write_text(version, encoding="utf-8")
    entry = BUILD / "setup_entry.py"
    entry.write_text(chr(10).join([
        "import sys",
        "from pathlib import Path",
        "sys.path.insert(0, str(Path(__file__).resolve().parents[2]))",
        "from installer.__main__ import main",
        "sys.exit(main())",
    ]) + chr(10), encoding="utf-8")
    spec = BUILD / "setup.spec"
    spec.write_text(chr(10).join([
        "# -*- mode: python ; coding: utf-8 -*-",
        "datas = [",
        "    (r'%s', '.')," % payload,
        "    (r'%s', '.')," % version_file,
        "    (r'%s', 'installer-assets')," % (ROOT / "assets" / "alicat.ico"),
        "]",
        "a = Analysis([r'%s'], pathex=[r'%s'], binaries=[], datas=datas," % (entry, ROOT),
        "               hiddenimports=[], hookspath=[], hooksconfig={},",
        "               runtime_hooks=[], excludes=['PIL','numpy','scipy','matplotlib',",
        "                        'pandas','tkinter','pytest','alicat_console'],",
        "               noarchive=False, optimize=0)",
        "pyz = PYZ(a.pure)",
        "exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='AlicatFlowConsole-Setup-%s',"
        "          debug=False, bootloader_ignore_signals=False, strip=False, upx=True,"
        "          console=False, disable_windowed_traceback=False, argv_emulation=False,"
        "          target_arch=None, codesign_identity=None, entitlements_file=None,"
        "          icon=[r'%s'])" % (version, ROOT / "assets" / "alicat.ico"),
        "",
    ]), encoding="utf-8")
    run([PYTHON, "-m", "PyInstaller", "--noconfirm", "--clean",
         "--distpath", str(OUT), "--workpath", str(BUILD / "setup-work"), str(spec)])
    return OUT / ("AlicatFlowConsole-Setup-%s.exe" % version)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-uninstaller", action="store_true")
    args = parser.parse_args()

    if not APP.is_dir():
        raise SystemExit("build the application first (dist/AlicatFlowConsole)")
    BUILD.mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    version = app_version()

    if not args.skip_uninstaller or not UNINSTALLER.exists():
        uninstaller = build_uninstaller()
        print("uninstaller: %.1f MB" % (uninstaller.stat().st_size / 1e6))

    payload = build_payload()
    print("payload: %.1f MB" % (payload.stat().st_size / 1e6))
    setup = build_setup(version, payload)
    print("setup: %s (%.1f MB)" % (setup.name, setup.stat().st_size / 1e6))

    (OUT / "build.json").write_text(json.dumps({
        "version": version,
        "setup": setup.name,
        "setup_bytes": setup.stat().st_size,
        "payload_bytes": payload.stat().st_size,
        "uninstaller_bytes": UNINSTALLER.stat().st_size,
    }, indent=2) + chr(10), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())