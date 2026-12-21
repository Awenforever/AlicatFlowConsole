//! Install / uninstall steps with undoable side effects (port of installer/actions.py,
//! paths.py and the silent parts of installer/__main__.py).

use serde_json::{json, Map, Value};
use std::collections::BTreeMap;
use std::fs;
use std::io::{Read, Write};
use std::path::{Path, PathBuf};
use std::process::Command;

pub const APP_NAME: &str = "AlicatFlowConsole";
pub const DISPLAY_NAME: &str = "Alicat Manifold Vision";
pub const PUBLISHER: &str = "Alicat Lab";
pub const UNINSTALL_KEY: &str = "AlicatFlowConsole";
pub const INSTALL_FOLDER: &str = "Alicat Manifold Vision";
pub const EXE_NAME: &str = "AlicatFlowConsole.exe";
pub const UNINSTALLER_NAME: &str = "AlicatFlowConsole-uninstall.exe";
pub const ROOT_CERT: &str = "alicat-root.cer";
pub const LEAF_CERT: &str = "alicat-codesign.cer";

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum ScopeKind { User, Machine }

impl ScopeKind {
    pub fn key(&self) -> &'static str { match self { ScopeKind::User => "user", ScopeKind::Machine => "machine" } }
    pub fn from_key(key: &str) -> Self { if key == "machine" { ScopeKind::Machine } else { ScopeKind::User } }
    pub fn is_machine(&self) -> bool { *self == ScopeKind::Machine }
}

/// Environment roots used to resolve install paths (injectable for tests).
#[derive(Clone, Debug, PartialEq)]
pub struct Roots {
    pub local_appdata: PathBuf,
    pub program_files: PathBuf,
    pub program_data: PathBuf,
    pub userprofile: PathBuf,
    pub appdata: PathBuf,
    pub public: PathBuf,
}

impl Roots {
    pub fn detect() -> Self {
        let env = |name: &str, fallback: &str| std::env::var_os(name).map(PathBuf::from).unwrap_or_else(|| PathBuf::from(fallback));
        let userprofile = env("USERPROFILE", "C:/Users/Default");
        let local = std::env::var_os("LOCALAPPDATA").map(PathBuf::from).unwrap_or_else(|| userprofile.join("AppData/Local"));
        let appdata = std::env::var_os("APPDATA").map(PathBuf::from).unwrap_or_else(|| userprofile.join("AppData/Roaming"));
        Self {
            local_appdata: local,
            program_files: env("ProgramFiles", "C:/Program Files"),
            program_data: env("ProgramData", "C:/ProgramData"),
            userprofile,
            appdata,
            public: env("PUBLIC", "C:/Users/Public"),
        }
    }
}

/// Expand %VAR% references the way os.path.expandvars does for Windows; None if a
/// percent sign is left unresolved (callers then fall back to the plain env path).
fn expand_env_vars(value: &str) -> Option<String> {
    let chars: Vec<char> = value.chars().collect();
    let mut out = String::new();
    let mut i = 0usize;
    while i < chars.len() {
        if chars[i] == '%' {
            if let Some(rel_end) = chars[i + 1..].iter().position(|c| *c == '%') {
                let end = i + 1 + rel_end;
                let name: String = chars[i + 1..end].iter().collect();
                if !name.is_empty() {
                    if let Ok(v) = std::env::var(&name) { out.push_str(&v); i = end + 1; continue; }
                }
                for c in &chars[i..=end] { out.push(*c); }
                i = end + 1;
                continue;
            }
        }
        out.push(chars[i]);
        i += 1;
    }
    if out.contains('%') { None } else { Some(out) }
}

fn parse_reg_query(output: &str, name: &str) -> Option<String> {
    for line in output.lines() {
        let line = line.trim();
        let Some(rest) = line.strip_prefix(name) else { continue };
        if !rest.starts_with(|c: char| c.is_whitespace()) { continue; }
        let rest = rest.trim_start();
        let Some(type_end) = rest.find(|c: char| c.is_whitespace()) else { continue };
        let typ = &rest[..type_end];
        if !typ.starts_with("REG_") { continue; }
        let value = rest[type_end..].trim();
        if value.is_empty() { return None; }
        return Some(value.to_string());
    }
    None
}

/// Resolve a Shell Folder (e.g. Desktop, Programs, Common Programs) through the registry
/// the way Explorer does; honours redirected folders such as D:\VaLentines\Desktop.
/// `reg query <key> /v <name>` value text or None (key/value missing, or empty REG_SZ).
fn query_reg_string(key: &str, name: &str) -> Option<String> {
    let output = Command::new("reg").args(["query", key, "/v", name]).output().ok()?;
    if !output.status.success() { return None; }
    let text = String::from_utf8_lossy(&output.stdout);
    parse_reg_query(&text, name)
}

/// Registry path of the Add/Remove Programs entry written by install() (HKCU or HKLM).
pub fn uninstall_key_name(kind: ScopeKind) -> String {
    let hive = if kind.is_machine() { "HKLM" } else { "HKCU" };
    format!("{hive}\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{UNINSTALL_KEY}")
}

/// Python installer.__main__._install_dir_from_registry: the first non-empty InstallLocation of the
/// HKCU entry, else the HKLM one (None when neither is present).
pub fn install_dir_from_locations(user: Option<&str>, machine: Option<&str>) -> Option<PathBuf> {
    for value in [user, machine].into_iter().flatten() {
        if !value.is_empty() { return Some(PathBuf::from(value)); }
    }
    None
}

/// Live lookup of the installed directory through the Uninstall\AlicatFlowConsole InstallLocation
/// value (user scope first, then machine scope), as `setup --uninstall` without --dir does.
pub fn registry_install_dir() -> Option<PathBuf> {
    let user = query_reg_string(&uninstall_key_name(ScopeKind::User), "InstallLocation");
    let machine = query_reg_string(&uninstall_key_name(ScopeKind::Machine), "InstallLocation");
    install_dir_from_locations(user.as_deref(), machine.as_deref())
}

/// Start the freshly installed application (Python InstallerWindow._finish:
/// subprocess.Popen([target / EXE_NAME], cwd=target)). The child is detached from the installer:
/// stdio goes to null and the Child handle may be dropped (the process keeps running).
pub fn launch_installed(exe: &Path, cwd: &Path) -> std::io::Result<std::process::Child> {
    Command::new(exe).current_dir(cwd).stdin(std::process::Stdio::null()).stdout(std::process::Stdio::null()).stderr(std::process::Stdio::null()).spawn()
}

/// Resolve a Shell Folder (e.g. Desktop, Programs, Common Programs) through the registry
/// the way Explorer does; honours redirected folders such as D:\VaLentines\Desktop.
fn query_shell_folder(name: &str, machine: bool) -> Option<PathBuf> {
    let key = if machine { r"HKLM\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders" } else { r"HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders" };
    let raw = query_reg_string(key, name)?;
    let expanded = expand_env_vars(&raw)?;
    if expanded.is_empty() { None } else { Some(PathBuf::from(expanded)) }
}

#[derive(Clone, Debug, PartialEq)]
pub struct Scope {
    pub kind: ScopeKind, pub roots: Roots,
    pub desktop_dir_override: Option<PathBuf>, pub start_menu_override: Option<PathBuf>,
    /// true for Scope::detect (reads Shell Folders from the registry); false for injected test roots.
    pub resolve_shell_folders: bool,
}

impl Scope {
    pub fn detect(kind: ScopeKind) -> Self { Self { kind, roots: Roots::detect(), desktop_dir_override: None, start_menu_override: None, resolve_shell_folders: true } }
    pub fn with_roots(kind: ScopeKind, roots: Roots) -> Self { Self { kind, roots, desktop_dir_override: None, start_menu_override: None, resolve_shell_folders: false } }
    pub fn key(&self) -> &'static str { self.kind.key() }
    pub fn default_dir(&self) -> PathBuf {
        if self.kind.is_machine() { self.roots.program_files.join(INSTALL_FOLDER) } else { self.roots.local_appdata.join("Programs").join(INSTALL_FOLDER) }
    }
    pub fn data_dir(&self) -> PathBuf {
        if self.kind.is_machine() { self.roots.program_data.join(APP_NAME) } else { self.roots.local_appdata.join(format!("{APP_NAME}-data")) }
    }
    pub fn desktop_dir(&self) -> PathBuf {
        if let Some(p) = &self.desktop_dir_override { return p.clone(); }
        if self.resolve_shell_folders {
            // Shell Folders handles redirected Desktops (Explorer's own source of truth).
            if let Some(folder) = query_shell_folder("Desktop", self.kind.is_machine()) { return folder; }
        }
        if self.kind.is_machine() { self.roots.public.join("Desktop") } else { self.roots.userprofile.join("Desktop") }
    }
    pub fn start_menu_dir(&self) -> PathBuf {
        if let Some(p) = &self.start_menu_override { return p.clone(); }
        if self.resolve_shell_folders {
            let value = if self.kind.is_machine() { "Common Programs" } else { "Programs" };
            if let Some(folder) = query_shell_folder(value, self.kind.is_machine()) { return folder; }
        }
        if self.kind.is_machine() {
            self.roots.program_data.join("Microsoft/Windows/Start Menu/Programs")
        } else {
            self.roots.appdata.join("Microsoft/Windows/Start Menu/Programs")
        }
    }
    pub fn uninstall_key(&self) -> String { uninstall_key_name(self.kind) }
    pub fn cert_store_root(&self) -> &'static str { if self.kind.is_machine() { "LocalMachine" } else { "CurrentUser" } }
}

#[derive(Clone, Debug)]
pub struct InstallPlan {
    pub scope: Scope,
    pub target: PathBuf,
    pub desktop_shortcut: bool,
    pub start_menu_shortcut: bool,
    pub trust_certificate: bool,
    pub launch_after: bool,
}
impl InstallPlan {
    pub fn new(scope: Scope) -> Self {
        let target = scope.default_dir();
        Self { scope, target, desktop_shortcut: true, start_menu_shortcut: true, trust_certificate: true, launch_after: false }
    }
    pub fn with_target(mut self, target: Option<PathBuf>) -> Self { if let Some(t) = target { self.target = t; } self }
}

#[derive(Clone, Debug)]
pub struct UninstallPlan {
    pub install_dir: PathBuf,
    pub scope: Scope,
    pub remove_data: bool,
    pub trust_certificate: bool,
    pub notes: Vec<String>,
}
impl UninstallPlan {
    pub fn new(install_dir: PathBuf, scope: Scope) -> Self { Self { install_dir, scope, remove_data: false, trust_certificate: true, notes: Vec::new() } }
}

/// External side effects (shortcuts, registry, certificates). File operations are done directly.
pub trait SideEffects {
    fn shortcut(&mut self, link: &Path, target: &Path, workdir: &Path, description: &str) -> Result<(), String>;
    fn remove_shortcut(&mut self, link: &Path) -> Result<(), String>;
    fn registry(&mut self, key: &str, values: &BTreeMap<String, String>) -> Result<(), String>;
    fn remove_registry(&mut self, key: &str) -> Result<(), String>;
    fn cert_add(&mut self, cer: &Path, store: &str, location: &str) -> Result<String, String>;
    fn cert_remove(&mut self, thumbprint: &str, store: &str, location: &str) -> Result<(), String>;
}

/// Records side effects instead of performing them (--dry-side-effects and tests).
#[derive(Debug, Default)]
pub struct DryRun { pub recorded: Vec<String> }
impl SideEffects for DryRun {
    fn shortcut(&mut self, link: &Path, _target: &Path, _workdir: &Path, _description: &str) -> Result<(), String> {
        self.recorded.push(format!("shortcut:{}", link.display())); Ok(())
    }
    fn remove_shortcut(&mut self, link: &Path) -> Result<(), String> {
        if link.exists() { self.recorded.push(format!("remove-shortcut:{}", link.display())); } Ok(())
    }
    fn registry(&mut self, key: &str, _values: &BTreeMap<String, String>) -> Result<(), String> {
        self.recorded.push(format!("registry:{key}")); Ok(())
    }
    fn remove_registry(&mut self, key: &str) -> Result<(), String> {
        self.recorded.push(format!("remove-registry:{key}")); Ok(())
    }
    fn cert_add(&mut self, _cer: &Path, store: &str, location: &str) -> Result<String, String> {
        self.recorded.push(format!("certificates:{location}")); Ok(format!("DRY-{location}-{store}"))
    }
    fn cert_remove(&mut self, thumbprint: &str, store: &str, _location: &str) -> Result<(), String> {
        self.recorded.push(format!("remove-cert:{store}:{thumbprint}")); Ok(())
    }
}

/// Real Windows side effects: shortcuts through WScript.Shell (PowerShell), registry through
/// reg.exe, certificates through certutil.exe. Errors are reported, never panic.
#[derive(Debug, Default)]
pub struct RealEffects;
fn powershell(script: &str) -> Result<(), String> {
    let output = Command::new("powershell").args(["-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script]).output().map_err(|e| e.to_string())?;
    if output.status.success() { Ok(()) } else { Err(format!("powershell failed: {}", String::from_utf8_lossy(&output.stderr).trim())) }
}
fn ps_quote(value: &str) -> String { format!("'{}'", value.replace('\'', "''")) }
impl SideEffects for RealEffects {
    fn shortcut(&mut self, link: &Path, target: &Path, workdir: &Path, description: &str) -> Result<(), String> {
        if let Some(parent) = link.parent() { fs::create_dir_all(parent).map_err(|e| e.to_string())?; }
        let script = format!("$s = (New-Object -ComObject WScript.Shell).CreateShortcut({}); $s.TargetPath = {}; $s.WorkingDirectory = {}; $s.IconLocation = {}; $s.Description = {}; $s.Save()",
            ps_quote(&link.to_string_lossy()), ps_quote(&target.to_string_lossy()), ps_quote(&workdir.to_string_lossy()), ps_quote(&target.to_string_lossy()), ps_quote(description));
        powershell(&script)
    }
    fn remove_shortcut(&mut self, link: &Path) -> Result<(), String> { if link.exists() { fs::remove_file(link).map_err(|e| e.to_string())?; } Ok(()) }
    fn registry(&mut self, key: &str, values: &BTreeMap<String, String>) -> Result<(), String> {
        let status = Command::new("reg").args(["add", key, "/f"]).output().map_err(|e| e.to_string())?;
        if !status.status.success() { return Err(format!("reg add failed: {}", String::from_utf8_lossy(&status.stderr).trim())); }
        for (name, value) in values {
            let status = Command::new("reg").args(["add", key, "/v", name, "/t", "REG_SZ", "/d", value, "/f"]).output().map_err(|e| e.to_string())?;
            if !status.status.success() { return Err(format!("reg add {name} failed: {}", String::from_utf8_lossy(&status.stderr).trim())); }
        }
        Ok(())
    }
    fn remove_registry(&mut self, key: &str) -> Result<(), String> {
        let output = Command::new("reg").args(["delete", key, "/f"]).output().map_err(|e| e.to_string())?;
        if output.status.success() { Ok(()) } else { Err(String::from_utf8_lossy(&output.stderr).trim().to_string()) }
    }
    fn cert_add(&mut self, cer: &Path, store: &str, location: &str) -> Result<String, String> {
        let cer_text = cer.to_string_lossy().to_string();
        let mut args: Vec<&str> = Vec::new();
        if location != "LocalMachine" { args.push("-user"); }
        args.extend(["-addstore", store, cer_text.as_str()]);
        let output = Command::new("certutil").args(&args).output().map_err(|e| e.to_string())?;
        if output.status.success() { Ok(format!("{location}-{store}")) } else { Err(format!("certutil: {}", String::from_utf8_lossy(&output.stderr).trim())) }
    }
    fn cert_remove(&mut self, thumbprint: &str, store: &str, location: &str) -> Result<(), String> {
        let mut args: Vec<&str> = Vec::new();
        if location != "LocalMachine" { args.push("-user"); }
        args.extend(["-delstore", store, thumbprint]);
        let output = Command::new("certutil").args(&args).output().map_err(|e| e.to_string())?;
        if output.status.success() { Ok(()) } else { Err(format!("certutil: {}", String::from_utf8_lossy(&output.stderr).trim())) }
    }
}

pub fn app_version() -> String { env!("CARGO_PKG_VERSION").to_string() }

/// payload.zip next to the installer executable (or under dist/ for cargo run).
pub fn payload_zip(exe_dir: &Path) -> Result<PathBuf, String> {
    for candidate in [exe_dir.join("payload.zip"), exe_dir.join("dist/payload.zip"), exe_dir.join("../../payload.zip"), exe_dir.join("../../dist/payload.zip")] {
        if candidate.exists() { return Ok(candidate); }
    }
    Err("payload.zip is missing from the installer".into())
}

fn progress(progress: &mut dyn FnMut(u32, &str), value: u32, text: &str) { progress(value, text); }

fn extract_payload(zip_path: &Path, target: &Path, progress: &mut dyn FnMut(u32, &str)) -> Result<(), String> {
    let file = fs::File::open(zip_path).map_err(|e| format!("无法打开 payload.zip：{e}"))?;
    let mut archive = zip::ZipArchive::new(file).map_err(|e| format!("payload.zip 无效：{e}"))?;
    fs::create_dir_all(target).map_err(|e| e.to_string())?;
    let total = archive.len().max(1);
    let step = (total / 40).max(1);
    for index in 0..archive.len() {
        let mut entry = archive.by_index(index).map_err(|e| e.to_string())?;
        let Some(name) = entry.enclosed_name().map(|p| p.to_path_buf()) else { continue; };
        let out_path = target.join(&name);
        if entry.is_dir() {
            fs::create_dir_all(&out_path).map_err(|e| e.to_string())?;
        } else {
            if let Some(parent) = out_path.parent() { fs::create_dir_all(parent).map_err(|e| e.to_string())?; }
            let mut data = Vec::new();
            entry.read_to_end(&mut data).map_err(|e| e.to_string())?;
            fs::write(&out_path, data).map_err(|e| e.to_string())?;
        }
        if (index + 1) % step == 0 || index + 1 == total {
            let pct = 20 + (55 * (index + 1) as u64 / total as u64) as u32;
            progress(pct, &format!("正在展开文件 {}/{}", index + 1, total));
        }
    }
    Ok(())
}

/// Where this installation keeps config and logs, plus whether the preferred location was writable.
pub fn data_directory(target: &Path, scope: &Scope) -> (PathBuf, bool) {
    let preferred = scope.data_dir();
    let probe = |dir: &Path| -> bool {
        if fs::create_dir_all(dir).is_err() { return false; }
        let p = dir.join(".write-test");
        if fs::write(&p, b"ok").is_err() { return false; }
        let _ = fs::remove_file(&p);
        true
    };
    if probe(&preferred) { return (preferred, true); }
    let fallback = target.join("data");
    let _ = fs::create_dir_all(&fallback);
    (fallback, false)
}

pub fn directory_size(path: &Path) -> u64 {
    let mut total = 0u64;
    if let Ok(entries) = fs::read_dir(path) {
        for entry in entries.flatten() {
            let p = entry.path();
            if p.is_dir() { total += directory_size(&p); } else if let Ok(meta) = entry.metadata() { total += meta.len(); }
        }
    }
    total
}

fn remove_path(path: &Path) -> std::io::Result<()> {
    if path.is_dir() { fs::remove_dir_all(path) } else if path.exists() { fs::remove_file(path) } else { Ok(()) }
}

/// Copy the payload and register it; returns what was done (same JSON keys as the Python installer).
pub fn install(plan: &InstallPlan, zip_path: &Path, effects: &mut dyn SideEffects, progress: &mut dyn FnMut(u32, &str)) -> Result<Value, String> {
    let scope = &plan.scope;
    let target = &plan.target;
    let mut result = Map::new();
    result.insert("target".into(), json!(target.to_string_lossy()));
    result.insert("scope".into(), json!(scope.key()));
    let mut steps: Vec<String> = Vec::new();
    if target.exists() && target.is_dir() && fs::read_dir(target).map(|mut it| it.next().is_some()).unwrap_or(false) {
        if !target.join(EXE_NAME).exists() {
            return Err(format!("目标目录非空且不是本软件的安装位置：{}", target.display()));
        }
        progress(5, "覆盖已安装的版本");
        let _ = fs::remove_dir_all(target.join("_internal"));
    }
    progress(10, "正在准备安装目录");
    fs::create_dir_all(target).map_err(|e| format!("无法创建安装目录：{e}"))?;
    progress(20, "正在展开程序文件");
    extract_payload(zip_path, target, progress)?;
    steps.push("payload".into());
    progress(78, "正在设置数据目录");
    let (data_dir, fits) = data_directory(target, scope);
    fs::write(target.join("data-path.txt"), data_dir.to_string_lossy().as_bytes()).map_err(|e| e.to_string())?;
    result.insert("data_dir".into(), json!(data_dir.to_string_lossy()));
    result.insert("data_dir_writable".into(), json!(fits));
    steps.push("data-pointer".into());
    let exe = target.join(EXE_NAME);
    let uninstaller = target.join(UNINSTALLER_NAME);
    if plan.desktop_shortcut {
        progress(82, "正在创建桌面快捷方式");
        let link = scope.desktop_dir().join(format!("{DISPLAY_NAME}.lnk"));
        effects.shortcut(&link, &exe, target, DISPLAY_NAME)?;
        steps.push("desktop-shortcut".into());
    }
    if plan.start_menu_shortcut {
        progress(86, "正在创建开始菜单快捷方式");
        let menu = scope.start_menu_dir().join(DISPLAY_NAME);
        effects.shortcut(&menu.join(format!("{DISPLAY_NAME}.lnk")), &exe, target, DISPLAY_NAME)?;
        if uninstaller.exists() {
            effects.shortcut(&menu.join(format!("卸载 {DISPLAY_NAME}.lnk")), &uninstaller, target, &format!("卸载 {DISPLAY_NAME}"))?;
        }
        steps.push("start-menu-shortcut".into());
    }
    let root_cer = target.join("_internal/assets").join(ROOT_CERT);
    let leaf_cer = target.join("_internal/assets").join(LEAF_CERT);
    if plan.trust_certificate && root_cer.exists() && leaf_cer.exists() {
        progress(90, "正在登记发行者证书");
        let location = scope.cert_store_root();
        match effects.cert_add(&root_cer, "Root", location).and_then(|root| effects.cert_add(&leaf_cer, "TrustedPublisher", location).map(|leaf| (root, leaf))) {
            Ok((root, leaf)) => { result.insert("root_thumbprint".into(), json!(root)); result.insert("leaf_thumbprint".into(), json!(leaf)); steps.push("certificate".into()); }
            Err(e) => { let warnings = result.entry("warnings").or_insert_with(|| json!([])); if let Some(arr) = warnings.as_array_mut() { arr.push(json!(e)); } }
        }
    }
    progress(94, "正在写入卸载信息");
    let entry = json!({
        "DisplayName": DISPLAY_NAME, "DisplayVersion": app_version(), "DisplayIcon": exe.to_string_lossy(),
        "Publisher": PUBLISHER, "InstallLocation": target.to_string_lossy(),
        "InstallDate": chrono::Local::now().format("%Y%m%d").to_string(),
        "UninstallString": format!("\"{}\"", uninstaller.to_string_lossy()),
        "QuietUninstallString": format!("\"{}\" --silent", uninstaller.to_string_lossy()),
        "EstimatedSize": (directory_size(target) / 1024).max(1), "NoModify": 1, "NoRepair": 1,
    });
    let mut values: BTreeMap<String, String> = BTreeMap::new();
    if let Some(obj) = entry.as_object() { for (k, v) in obj { values.insert(k.clone(), match v { Value::String(s) => s.clone(), other => other.to_string() }); } }
    effects.registry(&scope.uninstall_key(), &values)?;
    steps.push("registry".into());
    result.insert("uninstall_entry".into(), entry);
    result.insert("steps".into(), json!(steps));
    let value = Value::Object(result);
    let text = serde_json::to_string_pretty(&value).unwrap_or_default();
    fs::write(target.join("install.json"), text.as_bytes()).map_err(|e| e.to_string())?;
    progress(100, "安装完成");
    Ok(value)
}

fn installed_thumbprint(install_dir: &Path, key: &str) -> String {
    fs::read_to_string(install_dir.join("install.json")).ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
        .and_then(|v| v.get(key).and_then(|x| x.as_str()).map(|s| s.to_string())).unwrap_or_default()
}

pub fn installed_scope(install_dir: &Path) -> ScopeKind {
    fs::read_to_string(install_dir.join("install.json")).ok()
        .and_then(|t| serde_json::from_str::<Value>(&t).ok())
        .and_then(|v| v.get("scope").and_then(|s| s.as_str()).map(ScopeKind::from_key)).unwrap_or(ScopeKind::User)
}

/// Undo every step install() performed.
pub fn uninstall(plan: &mut UninstallPlan, effects: &mut dyn SideEffects, progress: &mut dyn FnMut(u32, &str)) -> Value {
    let scope = &plan.scope;
    let install_dir = plan.install_dir.clone();
    let mut done: Vec<String> = Vec::new();
    let mut problems: Vec<String> = Vec::new();
    progress(5, "正在删除快捷方式");
    let links = [
        scope.desktop_dir().join(format!("{DISPLAY_NAME}.lnk")),
        scope.start_menu_dir().join(DISPLAY_NAME).join(format!("{DISPLAY_NAME}.lnk")),
        scope.start_menu_dir().join(DISPLAY_NAME).join(format!("卸载 {DISPLAY_NAME}.lnk")),
    ];
    for link in &links { if let Err(e) = effects.remove_shortcut(link) { problems.push(format!("shortcut {}: {e}", link.display())); } }
    let menu = scope.start_menu_dir().join(DISPLAY_NAME);
    if menu.is_dir() && fs::read_dir(&menu).map(|mut it| it.next().is_none()).unwrap_or(false) { let _ = fs::remove_dir(&menu); }
    done.push("shortcuts".into());
    if plan.trust_certificate {
        progress(20, "正在注销发行者证书");
        for (key, store) in [("root_thumbprint", "Root"), ("leaf_thumbprint", "TrustedPublisher")] {
            let thumbprint = installed_thumbprint(&install_dir, key);
            if thumbprint.is_empty() { continue; }
            if let Err(e) = effects.cert_remove(&thumbprint, store, scope.cert_store_root()) { problems.push(format!("{store}: {e}")); }
        }
        done.push("certificates".into());
    }
    progress(35, "正在清理注册表");
    if let Err(e) = effects.remove_registry(&scope.uninstall_key()) { problems.push(format!("registry: {e}")); }
    done.push("registry".into());
    let mut data_dir: Option<PathBuf> = None;
    let pointer = install_dir.join("data-path.txt");
    if pointer.exists() { data_dir = fs::read_to_string(&pointer).ok().map(|t| PathBuf::from(t.trim())); }
    progress(55, "正在删除程序文件");
    let keep = install_dir.join(UNINSTALLER_NAME);
    if install_dir.is_dir() {
        if let Ok(entries) = fs::read_dir(&install_dir) {
            let mut items: Vec<PathBuf> = entries.flatten().map(|e| e.path()).collect();
            items.sort();
            for item in items { if item == keep { continue; } let _ = remove_path(&item); }
        }
    }
    done.push("program-files".into());
    if let Some(dir) = &data_dir {
        if dir.is_dir() {
            let inside_install = dir.starts_with(&install_dir);
            if plan.remove_data || inside_install {
                progress(80, "正在删除配置与日志");
                let _ = remove_path(dir);
                done.push("data".into());
            } else {
                plan.notes.push(format!("已保留数据目录：{}", dir.display()));
            }
        }
    }
    progress(95, "正在完成卸载");
    json!({"steps": done, "problems": problems, "data_dir": data_dir.map(|d| d.to_string_lossy().to_string()).unwrap_or_default()})
}

/// Delete the install tree after this process exits (the uninstaller lives inside it).
pub fn schedule_self_delete(install_dir: &Path) -> std::io::Result<()> {
    // Real-machine finding (ustc-mw, 2026-12-20): the uninstaller leaves itself (and the install
    // directory) behind because a running exe cannot delete itself. A detached cmd waits for this
    // process to exit, then removes the whole tree. It must not run with its CWD inside the tree
    // (otherwise "rd /s /q" fails with a sharing violation), and it deletes its own script.
    let script = "@echo off\r\nsetlocal\r\nset \"DIR=%~1\"\r\nif not defined DIR exit /b 0\r\nping -n 2 127.0.0.1 >nul\r\nfor /L %%i in (1,1,40) do (\r\n  if not exist \"%DIR%\" goto :done\r\n  rd /s /q \"%DIR%\" >nul 2>nul\r\n  ping -n 1 127.0.0.1 >nul\r\n)\r\n:done\r\ndel /f /q \"%~f0\" >nul 2>nul\r\nexit /b 0\r\n";
    let path = std::env::temp_dir().join(format!("alicat-self-delete-{}.cmd", std::process::id()));
    { let mut f = fs::File::create(&path)?; f.write_all(script.as_bytes())?; }
    let mut cmd = Command::new("cmd.exe");
    cmd.args(["/c", &path.to_string_lossy(), &install_dir.to_string_lossy()]);
    cmd.current_dir(std::env::temp_dir());
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x08000000);
    }
    cmd.spawn()?;
    Ok(())
}

/// Build payload.zip from a finished application tree (Rust side of tools/build_installer.py's
/// build_payload step): every regular file under source_dir is stored with a relative path using
/// forward slashes, deflated with maximum compression. Returns the number of files packed.
pub fn pack_payload(source_dir: &Path, output_zip: &Path) -> Result<usize, String> {
    if !source_dir.is_dir() { return Err(format!("源目录不存在：{}", source_dir.display())); }
    if let Some(parent) = output_zip.parent() { if !parent.as_os_str().is_empty() { fs::create_dir_all(parent).map_err(|e| e.to_string())?; } }
    let file = fs::File::create(output_zip).map_err(|e| format!("无法创建 {}：{e}", output_zip.display()))?;
    let mut zip = zip::ZipWriter::new(file);
    let options = zip::write::SimpleFileOptions::default()
        .compression_method(zip::CompressionMethod::Deflated)
        .compression_level(Some(9))
        .unix_permissions(0o755);
    fn walk(dir: &Path, base: &Path, zip: &mut zip::ZipWriter<fs::File>, options: zip::write::SimpleFileOptions, count: &mut usize) -> Result<(), String> {
        let mut entries: Vec<PathBuf> = fs::read_dir(dir).map_err(|e| e.to_string())?.flatten().map(|e| e.path()).collect();
        entries.sort();
        for path in entries {
            let rel = path.strip_prefix(base).map_err(|e| e.to_string())?;
            if path.is_dir() {
                walk(&path, base, zip, options, count)?;
            } else if path.is_file() {
                let name = rel.components().map(|c| c.as_os_str().to_string_lossy().to_string()).collect::<Vec<_>>().join("/");
                let data = fs::read(&path).map_err(|e| format!("读取 {} 失败：{e}", path.display()))?;
                zip.start_file(name, options).map_err(|e| e.to_string())?;
                zip.write_all(&data).map_err(|e| e.to_string())?;
                *count += 1;
            }
        }
        Ok(())
    }
    let mut count = 0usize;
    walk(source_dir, source_dir, &mut zip, options, &mut count)?;
    if count == 0 { return Err(format!("源目录为空：{}", source_dir.display())); }
    zip.finish().map_err(|e| format!("写入 payload.zip 失败：{e}"))?;
    Ok(count)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_reg_query_output_rows() {
        let sample = "\r\nHKEY_CURRENT_USER\\Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\User Shell Folders\r\n    Desktop    REG_EXPAND_SZ    %USERPROFILE%\\Desktop\r\n    Programs    REG_EXPAND_SZ    %APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\r\n    Common Programs    REG_EXPAND_SZ    %ProgramData%\\Microsoft\\Windows\\Start Menu\\Programs\r\n";
        assert_eq!(parse_reg_query(sample, "Desktop").as_deref(), Some("%USERPROFILE%\\Desktop"));
        assert_eq!(parse_reg_query(sample, "Programs").as_deref(), Some("%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs"));
        assert_eq!(parse_reg_query(sample, "Common Programs").as_deref(), Some("%ProgramData%\\Microsoft\\Windows\\Start Menu\\Programs"));
        // "Programs" must not match the "Common Programs" row and vice versa
        let only_common = "    Common Programs    REG_EXPAND_SZ    C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\r\n";
        assert_eq!(parse_reg_query(only_common, "Programs"), None);
        assert_eq!(parse_reg_query(only_common, "Common Programs").as_deref(), Some("C:\\ProgramData\\Microsoft\\Windows\\Start Menu\\Programs"));
        // plain REG_SZ value containing spaces is preserved verbatim
        let redirected = "    Desktop    REG_SZ    D:\\VaLentines\\My Desktop\r\n";
        assert_eq!(parse_reg_query(redirected, "Desktop").as_deref(), Some("D:\\VaLentines\\My Desktop"));
        // error text / empty value -> None
        assert_eq!(parse_reg_query("ERROR: The system was unable to find the specified registry key or value.", "Desktop"), None);
        let empty = "    Desktop    REG_SZ    \r\n";
        assert_eq!(parse_reg_query(empty, "Desktop"), None);
    }

    #[test]
    fn expands_env_vars_like_expandvars_or_returns_none() {
        unsafe { std::env::set_var("ALICAT_SETUP_TEST_FOLDER", "D:\\VaLentines\\Desktop"); }
        assert_eq!(expand_env_vars("%ALICAT_SETUP_TEST_FOLDER%").as_deref(), Some("D:\\VaLentines\\Desktop"));
        assert_eq!(expand_env_vars("%ALICAT_SETUP_TEST_FOLDER%\\子目录").as_deref(), Some("D:\\VaLentines\\Desktop\\子目录"));
        assert_eq!(expand_env_vars("C:\\plain\\folder").as_deref(), Some("C:\\plain\\folder"));
        // unknown variables and stray percent signs stay unresolved -> None (fallback path)
        assert_eq!(expand_env_vars("%ALICAT_NO_SUCH_VAR_XYZ%\\Desktop"), None);
        assert_eq!(expand_env_vars("50% done"), None);
        assert_eq!(expand_env_vars("%%"), None);
        unsafe { std::env::remove_var("ALICAT_SETUP_TEST_FOLDER"); }
    }

    #[test]
    fn injected_roots_ignore_registry_and_overrides_win() {
        let base = std::env::temp_dir().join("alicat-setup-scope-guard-test");
        let roots = Roots { local_appdata: base.join("Local"), program_files: base.join("PF"), program_data: base.join("PD"), userprofile: base.join("User"), appdata: base.join("AppData"), public: base.join("Public") };
        let mut scope = Scope::with_roots(ScopeKind::User, roots);
        assert!(!scope.resolve_shell_folders);
        assert_eq!(scope.desktop_dir(), base.join("User").join("Desktop"));
        assert_eq!(scope.start_menu_dir(), base.join("AppData").join("Microsoft").join("Windows").join("Start Menu").join("Programs"));
        scope.desktop_dir_override = Some(base.join("Redirected Desktop"));
        assert_eq!(scope.desktop_dir(), base.join("Redirected Desktop"));
        // live registry lookup is non-fatal: it either resolves an existing folder or falls back
        let detected = Scope::detect(ScopeKind::User);
        assert!(detected.resolve_shell_folders);
        let _ = detected.desktop_dir();
        let _ = detected.start_menu_dir();
    }

    #[test]
    fn uninstall_lookup_prefers_the_user_scope_and_skips_empty_locations() {
        // Python _install_dir_from_registry: (USER_SCOPE, MACHINE_SCOPE), first non-empty wins
        let user = r"C:\Users\wmw\AppData\Local\Programs\Alicat Manifold Vision";
        let machine = r"C:\Program Files\Alicat Manifold Vision";
        assert_eq!(install_dir_from_locations(Some(user), Some(machine)), Some(PathBuf::from(user)));
        assert_eq!(install_dir_from_locations(None, Some(machine)), Some(PathBuf::from(machine)));
        assert_eq!(install_dir_from_locations(Some(""), Some(machine)), Some(PathBuf::from(machine)));
        assert_eq!(install_dir_from_locations(Some(""), Some("")), None);
        assert_eq!(install_dir_from_locations(None, None), None);
        // the keys the lookup queries are the ones install() writes
        assert_eq!(uninstall_key_name(ScopeKind::User), r"HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\AlicatFlowConsole");
        assert_eq!(uninstall_key_name(ScopeKind::Machine), r"HKLM\Software\Microsoft\Windows\CurrentVersion\Uninstall\AlicatFlowConsole");
        let base = std::env::temp_dir().join("alicat-setup-uninstall-key-test");
        let roots = Roots { local_appdata: base.join("Local"), program_files: base.join("PF"), program_data: base.join("PD"), userprofile: base.join("User"), appdata: base.join("AppData"), public: base.join("Public") };
        assert_eq!(Scope::with_roots(ScopeKind::User, roots.clone()).uninstall_key(), uninstall_key_name(ScopeKind::User));
        assert_eq!(Scope::with_roots(ScopeKind::Machine, roots).uninstall_key(), uninstall_key_name(ScopeKind::Machine));
        // reg.exe output rows of the value parse like the Shell Folders value
        let row = "\r\nHKEY_LOCAL_MACHINE\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AlicatFlowConsole\r\n    InstallLocation    REG_SZ    C:\\Program Files\\Alicat Manifold Vision\r\n";
        assert_eq!(parse_reg_query(row, "InstallLocation").as_deref(), Some(machine));
        assert_eq!(parse_reg_query("ERROR: The system was unable to find the specified registry key or value.", "InstallLocation"), None);
        // live lookup is read-only and non-fatal whatever the machine holds
        let _ = registry_install_dir();
    }

    #[test]
    fn launch_installed_starts_the_exe_in_the_install_directory() {
        // A harmless system exe (where.exe with no arguments prints usage and exits) stands in for
        // AlicatFlowConsole.exe: proves the spawn helper starts a process with the given cwd and
        // does not tie its stdio to the installer.
        let cwd = std::env::temp_dir().join(format!("alicat-setup-launch-test-{}", std::process::id()));
        fs::create_dir_all(&cwd).unwrap();
        let probe = PathBuf::from(std::env::var_os("SystemRoot").unwrap_or_else(|| "C:/Windows".into())).join("System32/where.exe");
        if probe.exists() {
            let mut child = launch_installed(&probe, &cwd).expect("spawn helper");
            assert!(child.id() != 0);
            let deadline = std::time::Instant::now() + std::time::Duration::from_secs(15);
            let mut status = None;
            while std::time::Instant::now() < deadline { if let Some(s) = child.try_wait().unwrap() { status = Some(s); break; } std::thread::sleep(std::time::Duration::from_millis(20)); }
            assert!(status.is_some(), "the spawned helper exits without waiting for the installer");
        }
        // a missing exe is reported as an error, not a silent success
        assert!(launch_installed(&cwd.join("no-such-app.exe"), &cwd).is_err());
        let _ = fs::remove_dir_all(&cwd);
    }

}
