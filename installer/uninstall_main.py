"""Standalone uninstaller: no Qt, native message boxes via ctypes.

It is deliberately small (~10 MB) because it ships inside the application
payload: shipping a second Qt stack just to ask "really remove this?" would
add 40 MB to every download.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import sys
from pathlib import Path

MB_YESNO = 0x00000004
MB_ICONQUESTION = 0x00000020
MB_ICONINFORMATION = 0x00000040
MB_ICONERROR = 0x00000010
IDYES = 6


def message(text: str, title: str, flags: int) -> int:
    return ctypes.windll.user32.MessageBoxW(None, text, title, flags)


def _install_dir(explicit: str) -> Path:
    if explicit:
        return Path(explicit)
    return Path(sys.executable).resolve().parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="AlicatFlowConsole-uninstall")
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--remove-data", action="store_true")
    parser.add_argument("--no-cert", action="store_true")
    parser.add_argument("--dir", default="")
    parser.add_argument("--output", default="")
    args = parser.parse_args(argv)

    install_dir = _install_dir(args.dir)
    sys.path.insert(0, str(install_dir))
    try:
        from installer import actions
    except ImportError:
        message("找不到卸载组件，可能已被删除：\n%s" % install_dir,
                "卸载 AlicatFlowConsole", MB_ICONERROR)
        return 1

    if not args.silent:
        answer = message(
            "确定要卸载 Alicat Manifold Vision 吗？\n\n"
            "程序文件、快捷方式、发行者证书和「应用和功能」条目都会被移除。\n"
            "配置与日志默认保留。",
            "卸载 Alicat Manifold Vision", MB_YESNO | MB_ICONQUESTION)
        if answer != IDYES:
            return 0

    plan = actions.UninstallPlan(install_dir=install_dir,
                                 scope=actions.installed_scope(install_dir),
                                 remove_data=args.remove_data,
                                 trust_certificate=not args.no_cert)
    result = actions.uninstall(plan, progress=lambda _v, _t: None)
    result["notes"] = plan.notes
    if args.output:
        Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
    if not args.silent:
        lines = ["已卸载 Alicat Manifold Vision。"]
        lines.extend(plan.notes)
        if result.get("problems"):
            lines.append("需要注意：")
            lines.extend(result["problems"])
        message(chr(10).join(lines), "卸载完成", MB_ICONINFORMATION)

    actions.schedule_self_delete(install_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())