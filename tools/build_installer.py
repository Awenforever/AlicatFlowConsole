"""Build setup.exe and uninstall.exe from a finished application tree.

Order matters:
  1. uninstall.exe is built first and copied into the application tree, because
     the installer copies it out of the payload;
  2. the tree is zipped once into payload.zip;
  3. setup.exe embeds payload.zip and opens the wizard.

Outputs land in dist/installer/.  --console builds a debug setup that prints
tracebacks instead of swallowing them.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
APP = DIST / "AlicatFlowConsole"
OUT = DIST / "installer"
BUILD = ROOT / "build-installer"
PYTHON = str(ROOT / ".venv" / "Scripts" / "python.exe")
UNINSTALLER = APP / "AlicatFlowConsole-uninstall.exe"
ICON = ROOT / "assets" / "alicat.ico"
CHECK = ROOT / "assets" / "check.png"

COMMON_EXCLUDES = ("'PIL','numpy','scipy','matplotlib','pandas','tkinter','pytest',"
                   "'alicat_console'")


def app_version() -> str:
    for line in (ROOT / "alicat_console" / "__init__.py").read_text(encoding="utf-8").splitlines():
        if line.startswith("__version__"):
            return line.split("=")[1].strip().strip('"').strip("'")
    raise SystemExit("no __version__ in alicat_console/__init__.py")


def run(cmd) -> None:
    completed = subprocess.run(cmd, cwd=ROOT)
    if completed.returncode != 0:
        raise SystemExit("command failed: %s" % " ".join(cmd))


def write_entry(path: Path, module: str) -> None:
    """Entry script that leaves a traceback on disk if start-up fails."""
    path.write_text(chr(10).join([
        "import sys, tempfile, traceback",
        "from pathlib import Path",
        "",
        "ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))",
        "sys.path.insert(0, str(ROOT))",
        "",
        "try:",
        "    from %s import main" % module,
        "    sys.exit(main())",
        "except SystemExit:",
        "    raise",
        "except BaseException:",
        "    try:",
        "        Path(tempfile.gettempdir(), 'alicat-setup-error.log').write_text(",
        "            traceback.format_exc(), encoding='utf-8')",
        "    except Exception:",
        "        pass",
        "    raise",
    ]) + chr(10), encoding="utf-8")


def spec_for(name: str, entry: Path, datas: list, console: bool) -> str:
    data_lines = ["datas = ["]
    for source, target in datas:
        data_lines.append("    (r'%s', r'%s')," % (source, target))
    data_lines.append("]")
    icons = "[r'%s']" % ICON
    return chr(10).join(data_lines + [
        "",
        "a = Analysis([r'%s'], pathex=[r'%s'], binaries=[], datas=datas," % (entry, ROOT),
        "               hiddenimports=[], hookspath=[], hooksconfig={},",
        "               runtime_hooks=[], excludes=[%s]," % COMMON_EXCLUDES,
        "               noarchive=False, optimize=0)",
        "pyz = PYZ(a.pure)",
        "exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='%s'," % name,
        "          debug=False, bootloader_ignore_signals=False, strip=False, upx=True,",
        "          console=%s, disable_windowed_traceback=False, argv_emulation=False,"
        "          target_arch=None, codesign_identity=None, entitlements_file=None,"
        "          uac_admin=True, icon=%s)" % ("True" if console else "False", icons),
        "",
    ])


def build_uninstaller(console: bool) -> Path:
    entry = BUILD / "uninstall_entry.py"
    write_entry(entry, "installer.uninstall_main")
    spec = BUILD / "uninstall.spec"
    spec.write_text(spec_for("AlicatFlowConsole-uninstall", entry, [], console),
                    encoding="utf-8")
    run([PYTHON, "-m", "PyInstaller", "--noconfirm", "--clean",
         "--distpath", str(BUILD / "uninstall-dist"),
         "--workpath", str(BUILD / "uninstall-work"), str(spec)])
    produced = BUILD / "uninstall-dist" / "AlicatFlowConsole-uninstall.exe"
    shutil.copy2(produced, UNINSTALLER)
    return UNINSTALLER


def build_payload() -> Path:
    import zipfile

    payload = DIST / "payload.zip"
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for item in sorted(APP.rglob("*")):
            if item.is_file():
                bundle.write(item, item.relative_to(APP).as_posix())
    return payload


def build_setup(version: str, payload: Path, console: bool) -> Path:
    version_file = BUILD / "VERSION.txt"
    version_file.write_text(version, encoding="utf-8")
    entry = BUILD / "setup_entry.py"
    write_entry(entry, "installer.__main__")
    name = "AlicatFlowConsole-Setup-%s" % version
    spec = BUILD / "setup.spec"
    spec.write_text(spec_for(name, entry,
                             [(payload, "."), (version_file, "."),
                              (ICON, "installer-assets"),
                              (CHECK, "installer-assets")], console),
                    encoding="utf-8")
    run([PYTHON, "-m", "PyInstaller", "--noconfirm", "--clean",
         "--distpath", str(OUT), "--workpath", str(BUILD / "setup-work"), str(spec)])
    return OUT / (name + ".exe")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-uninstaller", action="store_true")
    parser.add_argument("--console", action="store_true",
                        help="build a console setup that prints tracebacks")
    args = parser.parse_args()

    if not APP.is_dir():
        raise SystemExit("build the application first (dist/AlicatFlowConsole)")
    BUILD.mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    version = app_version()

    if not args.skip_uninstaller or not UNINSTALLER.exists():
        uninstaller = build_uninstaller(args.console)
        print("uninstaller: %.1f MB" % (uninstaller.stat().st_size / 1e6))

    payload = build_payload()
    print("payload: %.1f MB" % (payload.stat().st_size / 1e6))
    setup = build_setup(version, payload, args.console)
    print("setup: %s (%.1f MB)" % (setup.name, setup.stat().st_size / 1e6))

    (OUT / "build.json").write_text(json.dumps({
        "version": version,
        "setup": setup.name,
        "setup_bytes": setup.stat().st_size,
        "payload_bytes": payload.stat().st_size,
        "uninstaller_bytes": UNINSTALLER.stat().st_size,
        "console": args.console,
    }, indent=2) + chr(10), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())