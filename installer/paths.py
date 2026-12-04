"""Where things go: install directory, shortcuts, registry keys.

Desktop and Start Menu are *not* assumed to be under the user profile: a
redirected Desktop (D:\\VaLentines\\Desktop on the lab machine) is normal on
Windows, and a shortcut written to %USERPROFILE%\\Desktop then never appears.
Both are resolved from the Shell Folders registry, which is what Explorer uses.
"""
from __future__ import annotations

import os
import winreg
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "AlicatFlowConsole"
DISPLAY_NAME = "Alicat Manifold Vision"
PUBLISHER = "Alicat Lab"
UNINSTALL_KEY = "AlicatFlowConsole"
# The install folder carries the product name, not the code name,
# so "Alicat Manifold Vision" is what the operator sees in Explorer.
INSTALL_FOLDER = DISPLAY_NAME


def _env(name: str) -> Path:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError("environment variable %s is not set" % name)
    return Path(value)


def shell_folder(name: str, machine: bool = False) -> Path | None:
    """Resolve a known folder the way Explorer does (handles redirection)."""
    hive = winreg.HKEY_LOCAL_MACHINE if machine else winreg.HKEY_CURRENT_USER
    subkey = (r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
              if not machine else
              r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
    try:
        with winreg.OpenKey(hive, subkey) as handle:
            raw, _kind = winreg.QueryValueEx(handle, name)
    except OSError:
        return None
    expanded = os.path.expandvars(raw)
    if not expanded or "%" in expanded:
        return None
    return Path(expanded)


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
            return program_files() / INSTALL_FOLDER
        return local_appdata() / "Programs" / INSTALL_FOLDER

    @property
    def data_dir(self) -> Path:
        if self.is_machine:
            return common_appdata() / APP_NAME
        return local_appdata() / (APP_NAME + "-data")

    @property
    def desktop_dir(self) -> Path:
        folder = shell_folder("Desktop", machine=self.is_machine)
        if folder is None:
            if self.is_machine:
                folder = Path(os.environ.get("PUBLIC", "C:/Users/Public")) / "Desktop"
            else:
                folder = _env("USERPROFILE") / "Desktop"
        return folder

    @property
    def start_menu_dir(self) -> Path:
        if self.is_machine:
            folder = shell_folder("Common Programs", machine=True)
            return folder or (common_appdata() / "Microsoft" / "Windows" / "Start Menu"
                              / "Programs")
        folder = shell_folder("Programs", machine=False)
        if folder is not None:
            return folder
        return (Path(os.environ.get("APPDATA", _env("USERPROFILE") / "AppData" / "Roaming"))
                / "Microsoft" / "Windows" / "Start Menu" / "Programs")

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