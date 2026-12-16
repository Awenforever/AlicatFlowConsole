"""Entry point for setup.exe and uninstall.exe.

    setup.exe                      opens the installer window
    setup.exe --silent --scope user --output r.json
    uninstall.exe                  opens the uninstaller window
    uninstall.exe --silent --output r.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _version() -> str:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    marker = base / "VERSION.txt"
    if marker.exists():
        return marker.read_text(encoding="utf-8").strip()
    return "0.0.0"


def _install_dir_from_registry() -> Path | None:
    from . import system
    from .paths import MACHINE_SCOPE, USER_SCOPE

    for scope in (USER_SCOPE, MACHINE_SCOPE):
        value = system.get_registry_string(scope.uninstall_key, "InstallLocation")
        if value:
            return Path(value)
    return None


def run_install(args: argparse.Namespace) -> int:

    from . import actions
    from .paths import scope_for

    if args.silent:
        plan = actions.InstallPlan(
            scope=scope_for(args.scope),
            target=Path(args.dir) if args.dir else None,
            desktop_shortcut=not args.no_shortcuts,
            start_menu_shortcut=not args.no_shortcuts,
            trust_certificate=not args.no_cert,
        )
        result = actions.install(plan, progress=lambda _v, _t: None)
        if args.output:
            Path(args.output).write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False))
        return 0

    from .ui import launch_installer

    return launch_installer(_version(), args.scope or "machine")


def run_uninstall(args: argparse.Namespace) -> int:
    from . import actions
    from .paths import scope_for

    install_dir = Path(args.dir) if args.dir else _install_dir_from_registry()
    if install_dir is None or not install_dir.exists():
        message = "找不到已安装的 AlicatFlowConsole。"
        if args.silent:
            print(message)
            return 1
        from PySide6.QtWidgets import QApplication, QMessageBox

        app = QApplication.instance() or QApplication([])
        QMessageBox.information(None, "卸载", message)
        return 1

    scope = scope_for(args.scope) if args.scope else actions.installed_scope(install_dir)
    if args.silent:
        plan = actions.UninstallPlan(install_dir=install_dir, scope=scope,
                                     remove_data=args.remove_data,
                                     trust_certificate=not args.no_cert)
        result = actions.uninstall(plan, progress=lambda _v, _t: None)
        result["notes"] = plan.notes
        if args.output:
            Path(args.output).write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False))
        actions.schedule_self_delete(install_dir)
        return 0

    from .ui import launch_uninstaller

    return launch_uninstaller(install_dir)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="AlicatFlowConsole-Setup")
    parser.add_argument("--uninstall", action="store_true",
                        help="run the uninstaller instead of the installer")
    parser.add_argument("--silent", action="store_true", help="no user interface")
    parser.add_argument("--scope", choices=("user", "machine"), default=None)
    parser.add_argument("--dir", default="")
    parser.add_argument("--no-shortcuts", action="store_true")
    parser.add_argument("--no-cert", action="store_true")
    parser.add_argument("--remove-data", action="store_true")
    parser.add_argument("--output", default="")
    parser.add_argument("--dry-side-effects", action="store_true",
                        help="record side effects instead of performing them")

    args = parser.parse_args(argv)

    from . import actions
    actions.set_dry_run(args.dry_side_effects)
    if args.uninstall:
        return run_uninstall(args)

    if args.silent:
        args.scope = args.scope or "user"
    return run_install(args)


if __name__ == "__main__":
    raise SystemExit(main())
