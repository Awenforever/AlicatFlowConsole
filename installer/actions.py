"""Install and uninstall steps, written so each one can be undone."""
from __future__ import annotations

import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import system
from .paths import (APP_NAME, DISPLAY_NAME, PUBLISHER, Scope, USER_SCOPE,
                    scope_for)

EXE_NAME = APP_NAME + ".exe"
UNINSTALLER_NAME = APP_NAME + "-uninstall.exe"
ROOT_CERT = "alicat-root.cer"
LEAF_CERT = "alicat-codesign.cer"

Progress = Callable[[int, str], None]

# Side effects outside the install tree (registry, certificates, shortcuts) can
# be recorded instead of performed.  The local round-trip test runs with this on
# because the build sandbox denies registry writes; real installs run it off.
DRY_SIDE_EFFECTS = False
RECORDED: list = []


def set_dry_run(flag: bool) -> None:
    global DRY_SIDE_EFFECTS
    DRY_SIDE_EFFECTS = flag
    RECORDED.clear()


def recorded_side_effects() -> list:
    return list(RECORDED)


def _noop(_value: int, _text: str) -> None:
    return None


@dataclass
class InstallPlan:
    scope: Scope = USER_SCOPE
    target: Path | None = None
    desktop_shortcut: bool = True
    start_menu_shortcut: bool = True
    trust_certificate: bool = True
    launch_after: bool = False

    def __post_init__(self) -> None:
        self.target = Path(self.target) if self.target else self.scope.default_dir


@dataclass
class UninstallPlan:
    install_dir: Path
    scope: Scope = USER_SCOPE
    remove_data: bool = False
    trust_certificate: bool = True
    notes: list = field(default_factory=list)


def payload_zip() -> Path:
    """The bundled application archive next to this executable."""
    if getattr(sys, "frozen", False):
        base = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        base = Path(__file__).resolve().parents[1] / "dist"
    for candidate in (base / "payload.zip", base / "dist" / "payload.zip"):
        if candidate.exists():
            return candidate
    raise RuntimeError("payload.zip is missing from the installer")


def _extract_payload(target: Path, progress: Progress) -> None:
    archive = payload_zip()
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()
        step = max(1, len(names) // 40)
        for index, name in enumerate(names, start=1):
            bundle.extract(name, target)
            if index % step == 0:
                progress(20 + int(55 * index / len(names)),
                         "正在展开文件 %d/%d" % (index, len(names)))


def data_directory(target: Path, scope: Scope) -> tuple[Path, bool]:
    """Where this installation keeps config and logs, plus whether it fits."""
    preferred = scope.data_dir
    try:
        preferred.mkdir(parents=True, exist_ok=True)
        probe = preferred / ".write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return preferred, True
    except OSError:
        # A locked-down profile (or a sandbox) can refuse the default location;
        # keeping the data inside the install tree still gives a clean uninstall.
        fallback = target / "data"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback, False


def _side_effect(kind: str, detail: str, action: Callable[[], None]) -> None:
    if DRY_SIDE_EFFECTS:
        RECORDED.append("%s:%s" % (kind, detail))
        return
    action()


def install(plan: InstallPlan, progress: Progress = _noop) -> dict:
    """Copy the payload and register it; returns what was done."""
    scope = plan.scope
    target: Path = plan.target  # type: ignore[assignment]
    result: dict = {"target": str(target), "scope": scope.key, "steps": []}

    if target.exists() and any(target.iterdir()):
        if not (target / EXE_NAME).exists():
            raise RuntimeError("目标目录非空且不是本软件的安装位置：%s" % target)
        progress(5, "覆盖已安装的版本")
        shutil.rmtree(target / "_internal", ignore_errors=True)

    progress(10, "正在准备安装目录")
    target.mkdir(parents=True, exist_ok=True)

    progress(20, "正在展开程序文件")
    _extract_payload(target, progress)
    result["steps"].append("payload")

    progress(78, "正在设置数据目录")
    data_dir, fits = data_directory(target, scope)
    (target / "data-path.txt").write_text(str(data_dir), encoding="utf-8")
    result["data_dir"] = str(data_dir)
    result["data_dir_writable"] = fits
    result["steps"].append("data-pointer")

    exe = target / EXE_NAME
    uninstaller = target / UNINSTALLER_NAME

    if plan.desktop_shortcut:
        progress(82, "正在创建桌面快捷方式")
        link = scope.desktop_dir / (DISPLAY_NAME + ".lnk")
        _side_effect("desktop-shortcut", str(link), lambda: system.create_shortcut(
            link, exe, workdir=target, icon=exe, description=DISPLAY_NAME))
        result["steps"].append("desktop-shortcut")

    if plan.start_menu_shortcut:
        progress(86, "正在创建开始菜单快捷方式")
        menu = scope.start_menu_dir / DISPLAY_NAME
        app_link = menu / (DISPLAY_NAME + ".lnk")
        _side_effect("start-menu-shortcut", str(app_link), lambda: system.create_shortcut(
            app_link, exe, workdir=target, icon=exe, description=DISPLAY_NAME))
        if uninstaller.exists():
            off_link = menu / ("卸载 " + DISPLAY_NAME + ".lnk")
            _side_effect("start-menu-uninstall", str(off_link), lambda: system.create_shortcut(
                off_link, uninstaller, workdir=target, icon=uninstaller,
                description="卸载 " + DISPLAY_NAME))
        result["steps"].append("start-menu-shortcut")

    root_cer = target / "_internal" / "assets" / ROOT_CERT
    leaf_cer = target / "_internal" / "assets" / LEAF_CERT
    if plan.trust_certificate and root_cer.exists() and leaf_cer.exists():
        progress(90, "正在登记发行者证书")
        location = scope.cert_store_root
        if DRY_SIDE_EFFECTS:
            RECORDED.append("certificates:" + location)
            result["steps"].append("certificate")
        else:
            # A failure here must not lose an otherwise good install: the app
            # still runs unsigned, only the publisher prompt comes back.
            try:
                result["root_thumbprint"] = system.cert_add(root_cer, "Root", location)
                result["leaf_thumbprint"] = system.cert_add(
                    leaf_cer, "TrustedPublisher", location)
                result["steps"].append("certificate")
            except Exception as error:  # noqa: BLE001 - reported, not raised
                result.setdefault("warnings", []).append(str(error))

    progress(94, "正在写入卸载信息")
    entry = {
        "DisplayName": DISPLAY_NAME,
        "DisplayVersion": app_version(),
        "DisplayIcon": str(exe),
        "Publisher": PUBLISHER,
        "InstallLocation": str(target),
        "InstallDate": datetime.date.today().strftime("%Y%m%d"),
        "UninstallString": '"%s"' % uninstaller,
        "QuietUninstallString": '"%s" --silent' % uninstaller,
        "EstimatedSize": max(1, system.directory_size(target) // 1024),
        "NoModify": 1,
        "NoRepair": 1,
    }
    _side_effect("registry", scope.uninstall_key,
                 lambda: system.set_registry_strings(scope.uninstall_key, entry))
    result["steps"].append("registry")
    result["uninstall_entry"] = entry

    (target / "install.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    progress(100, "安装完成")
    return result


def app_version() -> str:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    marker = base / "VERSION.txt"
    if marker.exists():
        return marker.read_text(encoding="utf-8").strip() or "0.0.0"
    package = Path(__file__).resolve().parents[1] / "alicat_console" / "__init__.py"
    try:
        for line in package.read_text(encoding="utf-8").splitlines():
            if line.startswith("__version__"):
                return line.split("=")[1].strip().strip(chr(34)).strip(chr(39))
    except OSError:
        pass
    return "0.0.0"


def _installed_thumbprint(install_dir: Path, key: str) -> str:
    marker = install_dir / "install.json"
    if not marker.exists():
        return ""
    try:
        return str(json.loads(marker.read_text(encoding="utf-8")).get(key, ""))
    except (OSError, json.JSONDecodeError):
        return ""


def installed_scope(install_dir: Path) -> Scope:
    marker = Path(install_dir) / "install.json"
    if marker.exists():
        try:
            return scope_for(str(json.loads(marker.read_text(encoding="utf-8")).get(
                "scope", "user")))
        except (OSError, json.JSONDecodeError):
            pass
    return USER_SCOPE


def uninstall(plan: UninstallPlan, progress: Progress = _noop) -> dict:
    """Undo every step install() performed."""
    scope = plan.scope
    install_dir = Path(plan.install_dir)
    done: list = []
    problems: list = []

    progress(5, "正在删除快捷方式")
    links = [
        scope.desktop_dir / (DISPLAY_NAME + ".lnk"),
        scope.start_menu_dir / DISPLAY_NAME / (DISPLAY_NAME + ".lnk"),
        scope.start_menu_dir / DISPLAY_NAME / ("卸载 " + DISPLAY_NAME + ".lnk"),
    ]
    for link in links:
        if DRY_SIDE_EFFECTS:
            if link.exists():
                RECORDED.append("remove-shortcut:" + str(link))
            continue
        system.remove_path(link)
    menu = scope.start_menu_dir / DISPLAY_NAME
    if not DRY_SIDE_EFFECTS and menu.is_dir() and not any(menu.iterdir()):
        menu.rmdir()
    done.append("shortcuts")

    if plan.trust_certificate:
        progress(20, "正在注销发行者证书")
        for key, store in (("root_thumbprint", "Root"),
                           ("leaf_thumbprint", "TrustedPublisher")):
            thumbprint = _installed_thumbprint(install_dir, key)
            if not thumbprint:
                continue
            if DRY_SIDE_EFFECTS:
                RECORDED.append("remove-cert:%s:%s" % (store, thumbprint))
                continue
            try:
                system.cert_remove(thumbprint, store, scope.cert_store_root)
            except Exception as error:  # noqa: BLE001 - uninstall must continue
                problems.append("%s: %s" % (store, error))
        done.append("certificates")

    progress(35, "正在清理注册表")
    if DRY_SIDE_EFFECTS:
        RECORDED.append("remove-registry:" + scope.uninstall_key)
    else:
        try:
            system.delete_registry_key(scope.uninstall_key)
        except Exception as error:  # noqa: BLE001
            problems.append("registry: %s" % error)
    done.append("registry")

    data_dir = None
    pointer = install_dir / "data-path.txt"
    if pointer.exists():
        try:
            data_dir = Path(pointer.read_text(encoding="utf-8").strip())
        except OSError:
            data_dir = None

    progress(55, "正在删除程序文件")
    keep = install_dir / UNINSTALLER_NAME
    if install_dir.is_dir():
        for item in sorted(install_dir.iterdir()):
            if item == keep:
                continue
            system.remove_path(item)
    done.append("program-files")

    if data_dir is not None and data_dir.is_dir():
        inside_install = install_dir in data_dir.parents or data_dir.parent == install_dir
        if plan.remove_data or inside_install:
            progress(80, "正在删除配置与日志")
            system.remove_path(data_dir)
            done.append("data")
        else:
            plan.notes.append("已保留数据目录：%s" % data_dir)

    progress(95, "正在完成卸载")
    return {"steps": done, "problems": problems,
            "data_dir": str(data_dir) if data_dir else ""}


def schedule_self_delete(install_dir: Path) -> None:
    """Delete the install tree after this process exits (the uninstaller lives in it)."""
    script = chr(10).join([
        "param([string]$Dir)",
        "$deadline = (Get-Date).AddSeconds(30)",
        "while ((Get-Date) -lt $deadline -and (Test-Path -LiteralPath $Dir)) {",
        "    try { Remove-Item -LiteralPath $Dir -Recurse -Force -ErrorAction Stop }",
        "    catch { Start-Sleep -Milliseconds 300 }",
        "}",
    ])
    handle, name = tempfile.mkstemp(suffix=".ps1")
    os.close(handle)
    path = Path(name)
    path.write_text(script, encoding="utf-8-sig")
    subprocess.Popen(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
         "-File", str(path), str(install_dir)],
        creationflags=system.CREATE_NO_WINDOW)
