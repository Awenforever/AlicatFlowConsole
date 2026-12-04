"""Windows primitives the installer needs: registry, shortcuts, certificates.

Registry work uses the stdlib winreg module rather than PowerShell: a registry
write through a generated script kept failing with PSNotSupportedException on
one host, and there is no reason to route a native API through a shell.
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import tempfile
import winreg
from pathlib import Path

CREATE_NO_WINDOW = 0x08000000


# -- registry ------------------------------------------------------------
def _split_key(key: str) -> tuple[int, str]:
    """Turn HKLM\\Software\\X into (hive constant, subkey path)."""
    if "\\" in key:
        hive_name, subkey = key.split("\\", 1)
    else:
        hive_name, subkey = key, ""
    hives = {
        "HKCU": winreg.HKEY_CURRENT_USER,
        "HKLM": winreg.HKEY_LOCAL_MACHINE,
        "HKCR": winreg.HKEY_CLASSES_ROOT,
        "HKU": winreg.HKEY_USERS,
    }
    hive = hives.get(hive_name.upper())
    if hive is None:
        raise ValueError("unknown registry hive: %s" % hive_name)
    return hive, subkey


def set_registry_strings(key: str, values: dict) -> None:
    hive, subkey = _split_key(key)
    with winreg.CreateKeyEx(hive, subkey, 0, winreg.KEY_WRITE) as handle:
        for name, value in values.items():
            if isinstance(value, int):
                winreg.SetValueEx(handle, name, 0, winreg.REG_DWORD, value)
            else:
                winreg.SetValueEx(handle, name, 0, winreg.REG_SZ, str(value))


def get_registry_string(key: str, name: str) -> str:
    hive, subkey = _split_key(key)
    try:
        with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as handle:
            value, _kind = winreg.QueryValueEx(handle, name)
            return str(value)
    except OSError:
        return ""


def delete_registry_key(key: str) -> None:
    hive, subkey = _split_key(key)
    try:
        winreg.DeleteKeyEx(hive, subkey, winreg.KEY_WOW64_64KEY, 0)
    except OSError:
        pass


# -- process helpers -----------------------------------------------------
def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def quote(value: str | Path) -> str:
    """PowerShell single-quoted literal."""
    return "'" + str(value).replace("'", "''") + "'"


def run_powershell(script: str, timeout: int = 300) -> tuple[int, str]:
    handle, name = tempfile.mkstemp(suffix=".ps1")
    os.close(handle)
    path = Path(name)
    try:
        # PowerShell 5.1 reads a UTF-8 file without a BOM as ANSI and mangles
        # every Chinese character in the script; utf-8-sig is mandatory.
        path.write_text(script, encoding="utf-8-sig")
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(path)],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, creationflags=CREATE_NO_WINDOW)
        output = (completed.stdout or "") + (completed.stderr or "")
        return completed.returncode, output.strip()
    finally:
        path.unlink(missing_ok=True)


# -- shortcuts -----------------------------------------------------------
def create_shortcut(link: Path, target: Path, arguments: str = "",
                    workdir: Path | None = None, icon: Path | None = None,
                    description: str = "") -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    script = chr(10).join([
        "$ErrorActionPreference = 'Stop'",
        "$shell = New-Object -ComObject WScript.Shell",
        "$link = $shell.CreateShortcut(%s)" % quote(link),
        "$link.TargetPath = %s" % quote(target),
        "$link.Arguments = %s" % quote(arguments),
        "$link.WorkingDirectory = %s" % quote(workdir or target.parent),
        "$link.IconLocation = %s" % quote(icon or target),
        "$link.Description = %s" % quote(description or target.stem),
        "$link.Save()",
    ])
    code, output = run_powershell(script)
    if code != 0 or not link.exists():
        raise RuntimeError("could not create shortcut %s: %s" % (link, output[-300:]))


# -- files ---------------------------------------------------------------
def remove_path(path: Path) -> None:
    import shutil

    try:
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.is_dir():
            shutil.rmtree(path)
    except FileNotFoundError:
        pass


def directory_size(path: Path) -> int:
    total = 0
    for item in path.rglob("*"):
        try:
            if item.is_file():
                total += item.stat().st_size
        except OSError:
            pass
    return total


# -- certificates --------------------------------------------------------
_CERT_SCRIPT = chr(10).join([
    "param([string]$Pfx, [string]$Store, [string]$Location, [string]$Mode, [string]$Thumbprint)",
    "Add-Type -AssemblyName System.Security | Out-Null",
    "$s = [System.Security.Cryptography.X509Certificates.X509Store]::new($Store, $Location)",
    "$flags = if ($Mode -eq 'read') { 'ReadOnly' } else { 'ReadWrite' }",
    "$s.Open([System.Security.Cryptography.X509Certificates.OpenFlags]::$flags)",
    "if ($Mode -eq 'add') {",
    "    $c = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new($Pfx)",
    "    $have = @($s.Certificates | Where-Object { $_.Thumbprint -eq $c.Thumbprint })",
    "    if ($have.Count -eq 0) { $s.Add($c) }",
    "    Write-Output $c.Thumbprint",
    "} elseif ($Mode -eq 'remove') {",
    "    $have = @($s.Certificates | Where-Object { $_.Thumbprint -eq $Thumbprint })",
    "    foreach ($c in $have) { $s.Remove($c) }",
    "    Write-Output $have.Count",
    "} else {",
    "    $have = @($s.Certificates | Where-Object { $_.Thumbprint -eq $Thumbprint })",
    "    if ($have.Count -gt 0) { Write-Output 'yes' } else { Write-Output 'no' }",
    "}",
    "$s.Close()",
])


def _cert_call(mode: str, store: str, location: str, cer: Path | None = None,
               thumbprint: str = "") -> str:
    handle, name = tempfile.mkstemp(suffix=".ps1")
    os.close(handle)
    script = Path(name)
    try:
        script.write_text(_CERT_SCRIPT, encoding="utf-8-sig")
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(script), "-Pfx", str(cer or ""), "-Store", store,
             "-Location", location, "-Mode", mode, "-Thumbprint", thumbprint],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=120, creationflags=CREATE_NO_WINDOW)
        output = (completed.stdout or "") + (completed.stderr or "")
        if completed.returncode != 0:
            raise RuntimeError("certificate %s failed: %s" % (mode, output[-300:]))
        return output.strip().splitlines()[-1].strip() if output.strip() else ""
    finally:
        script.unlink(missing_ok=True)


def cert_add(cer: Path, store: str, location: str) -> str:
    return _cert_call("add", store, location, cer=cer)


def cert_remove(thumbprint: str, store: str, location: str) -> None:
    if thumbprint:
        _cert_call("remove", store, location, thumbprint=thumbprint)


def cert_present(thumbprint: str, store: str, location: str) -> bool:
    return _cert_call("check", store, location, thumbprint=thumbprint).endswith("yes")