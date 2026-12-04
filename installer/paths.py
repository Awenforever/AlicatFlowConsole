"""Where things go: install directory, shortcuts, registry keys."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "AlicatFlowConsole"
DISPLAY_NAME = "Alicat Manifold Vision"
PUBLISHER = "Alicat Lab"
UNINSTALL_KEY = "AlicatFlowConsole"


def _env(name: str) -> Path:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError("environment variable %s is not set" % name)
    return Path(value)


def local_appdata() -> Path:
    return _env("LOCALAPPDATA")


def program_files() -> Path:
    value = os.environ.get("ProgramFiles")
    return Path(value) if value else Path("C:/Program Files")


def common_appdata() -> Path:
    return _env("ProgramData")


@dataclass(frozen=True)
class Scope:
    """One install scope: where the program, shortcuts and keys live."""

    key: str

    @property
    def is_machine(self) -> bool:
        return self.key == "machine"

    @property
    def default_dir(self) -> Path:
        if self.is_machine:
            return program_files() / APP_NAME
        return local_appdata() / "Programs" / APP_NAME

    @property
    def data_dir(self) -> Path:
        if self.is_machine:
            return common_appdata() / APP_NAME
        return local_appdata() / (APP_NAME + "-data")

    @property
    def desktop_dir(self) -> Path:
        if self.is_machine:
            return Path(os.environ.get("PUBLIC", "C:/Users/Public")) / "Desktop"
        from_desktop = os.environ.get("USERPROFILE")
        base = Path(from_desktop) if from_desktop else _env("USERPROFILE")
        return base / "Desktop"

    @property
    def start_menu_dir(self) -> Path:
        if self.is_machine:
            return common_appdata() / "Microsoft" / "Windows" / "Start Menu" / "Programs"
        return (local_appdata() / ".." / "Roaming" / "Microsoft" / "Windows"
                / "Start Menu" / "Programs").resolve()

    @property
    def uninstall_key(self) -> str:
        hive = "HKLM" if self.is_machine else "HKCU"
        return (hive + "\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\"
                + UNINSTALL_KEY)

    @property
    def cert_store_root(self) -> str:
        return "LocalMachine" if self.is_machine else "CurrentUser"


USER_SCOPE = Scope("user")
MACHINE_SCOPE = Scope("machine")


def scope_for(key: str) -> Scope:
    return MACHINE_SCOPE if key == "machine" else USER_SCOPE