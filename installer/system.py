"""Windows primitives: registry, shortcuts, certificates, session checks."""
from __future__ import annotations

import ctypes
import os
import subprocess
import tempfile
import winreg
from pathlib import Path

CREATE_NO_WINDOW = 0x08000000


# -- session -------------------------------------------------------------
def session_id() -> int:
    value = ctypes.c_ulong()
    try:
        ctypes.windll.kernel32.ProcessIdToSessionId(
            ctypes.windll.kernel32.GetCurrentProcessId(), ctypes.byref(value))
    except Exception:
        return -1
    return int(value.value)


def is_interactive() -> bool:
    """True when this process can show UI and get operator consent.

    Adding a certificate to the per-user Root store is refused with
    ERROR_NOT_SUPPORTED in session 0 (an SSH or service context), because
    Windows wants to show a consent dialog first.
    """
    return session_id() != 0 and bool(os.environ.get("SESSIONNAME"))


# -- registry ------------------------------------------------------------
def _split_key(key: str) -> tuple:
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


def quote(value) -> str:
    """PowerShell single-quoted literal."""
    return "'" + str(value).replace("'", "''") + "'"


def _decode(raw: bytes) -> str:
    """PowerShell 5.1 writes errors in the console code page, not UTF-8."""
    if not raw:
        return ""
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("gbk", errors="replace")


def run_powershell(script: str, timeout: int = 300) -> tuple:
    handle, name = tempfile.mkstemp(suffix=".ps1")
    os.close(handle)
    path = Path(name)
    try:
        # PowerShell 5.1 reads a BOM-less UTF-8 file as ANSI and mangles every
        # Chinese character in the script; utf-8-sig is mandatory.
        path.write_text(script, encoding="utf-8-sig")
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(path)],
            capture_output=True, timeout=timeout,
            creationflags=CREATE_NO_WINDOW)
        output = _decode(completed.stdout or b"") + _decode(completed.stderr or b"")
        return completed.returncode, output.strip()
    finally:
        path.unlink(missing_ok=True)


# -- shortcuts -----------------------------------------------------------
def create_shortcut(link: Path, target: Path, arguments: str = "",
                    workdir=None, icon=None, description: str = "") -> None:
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
    "param([string]$Cer, [string]$Store, [string]$Location, [string]$Mode, [string]$Thumbprint)",
    "$ErrorActionPreference = 'Stop'",
    "Add-Type -AssemblyName System.Security | Out-Null",
    "$s = [System.Security.Cryptography.X509Certificates.X509Store]::new($Store, $Location)",
    "$flags = if ($Mode -eq 'read') { 'ReadOnly' } else { 'ReadWrite' }",
    "$s.Open([System.Security.Cryptography.X509Certificates.OpenFlags]::$flags)",
    "try {",
    "    if ($Mode -eq 'add') {",
    "        $c = [System.Security.Cryptography.X509Certificates.X509Certificate2]::new($Cer)",
    "        $have = @($s.Certificates | Where-Object { $_.Thumbprint -eq $c.Thumbprint })",
    "        if ($have.Count -eq 0) { $s.Add($c) }",
    "        Write-Output ('THUMBPRINT ' + $c.Thumbprint)",
    "    } elseif ($Mode -eq 'remove') {",
    "        $have = @($s.Certificates | Where-Object { $_.Thumbprint -eq $Thumbprint })",
    "        foreach ($c in $have) { $s.Remove($c) }",
    "        Write-Output ('REMOVED ' + $have.Count)",
    "    } else {",
    "        $have = @($s.Certificates | Where-Object { $_.Thumbprint -eq $Thumbprint })",
    "        Write-Output ('PRESENT ' + $have.Count)",
    "    }",
    "} finally {",
    "    $s.Close()",
    "}",
])


def _cert_call(mode: str, store: str, location: str, cer=None,
               thumbprint: str = "") -> str:
    handle, name = tempfile.mkstemp(suffix=".ps1")
    os.close(handle)
    script = Path(name)
    try:
        script.write_text(_CERT_SCRIPT, encoding="utf-8-sig")
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-File", str(script), "-Cer", str(cer or ""), "-Store", store,
             "-Location", location, "-Mode", mode, "-Thumbprint", thumbprint],
            capture_output=True, timeout=120,
            creationflags=CREATE_NO_WINDOW)
        output = _decode(completed.stdout or b"") + _decode(completed.stderr or b"")
        if completed.returncode != 0:
            raise RuntimeError(_explain(output))
        return output.strip()
    finally:
        script.unlink(missing_ok=True)


def explain_not_supported() -> str:
    if not is_interactive():
        return ("非交互会话无法导入根证书：Windows 需要桌面授权对话框。"
                "请在桌面上双击安装包，或在安装后手动导入。")
    return "系统拒绝写入根证书存储（ERROR_NOT_SUPPORTED）。"


def _explain(output: str) -> str:
    """Turn a PowerShell failure into one sentence an operator can act on."""
    text = output.lower()
    if "0x80070032" in text or "not supported" in text or "不支持" in output:
        return explain_not_supported()
    if "access is denied" in text or "拒绝访问" in output or "Access Denied" in output:
        return "没有写入证书存储的权限；请改用「为所有用户安装」并以管理员运行。"
    # PowerShell prints "FullyQualifiedErrorId : SomeException" on its own line;
    # the sentence an operator needs is the one quoted after "Exception calling".
    for line in output.splitlines():
        stripped = line.strip()
        if stripped.startswith("+") or "FullyQualifiedErrorId" in stripped:
            continue
        if "Access is denied" in stripped or "拒绝访问" in stripped:
            return "没有写入证书存储的权限；请改用「为所有用户安装」并以管理员运行。"
        if "not supported" in stripped.lower() or "不支持" in stripped:
            return explain_not_supported()
    if not is_interactive():
        return explain_not_supported()
    if "Access is denied" in output or "拒绝访问" in output:
        return "没有写入证书存储的权限；请改用「为所有用户安装」并以管理员运行。"
    tail = [line for line in output.strip().splitlines() if line.strip()]
    return tail[-1][:200] if tail else "证书操作失败"


def cert_add(cer: Path, store: str, location: str) -> str:
    output = _cert_call("add", store, location, cer=cer)
    for line in output.splitlines():
        if line.startswith("THUMBPRINT "):
            return line.split(" ", 1)[1].strip()
    raise RuntimeError(_explain(output))


def cert_remove(thumbprint: str, store: str, location: str) -> None:
    if thumbprint:
        _cert_call("remove", store, location, thumbprint=thumbprint)


def cert_present(thumbprint: str, store: str, location: str) -> bool:
    # Reading through the Cert: provider works even where opening the store
    # for write is denied (a service account or a restricted sandbox).
    if not thumbprint:
        return False
    _code, output = run_powershell(
        "$found = @(Get-ChildItem 'Cert:\\%s\\%s' | Where-Object { $_.Thumbprint -eq '%s' }); "
        "if ($found.Count -gt 0) { 'yes' } else { 'no' }" % (location, store, thumbprint))
    return output.strip().endswith("yes")
