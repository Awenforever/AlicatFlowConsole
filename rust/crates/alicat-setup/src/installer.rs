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

#[derive(Clone, Debug, PartialEq)]
pub struct Scope { pub kind: ScopeKind, pub roots: Roots, pub desktop_dir_override: Option<PathBuf>, pub start_menu_override: Option<PathBuf> }

impl Scope {
    pub fn detect(kind: ScopeKind) -> Self { Self { kind, roots: Roots::detect(), desktop_dir_override: None, start_menu_override: None } }
    pub fn with_roots(kind: ScopeKind, roots: Roots) -> Self { Self { kind, roots, desktop_dir_override: None, start_menu_override: None } }
    pub fn key(&self) -> &'static str { self.kind.key() }
    pub fn default_dir(&self) -> PathBuf {
        if self.kind.is_machine() { self.roots.program_files.join(INSTALL_FOLDER) } else { self.roots.local_appdata.join("Programs").join(INSTALL_FOLDER) }
    }
    pub fn data_dir(&self) -> PathBuf {
        if self.kind.is_machine() { self.roots.program_data.join(APP_NAME) } else { self.roots.local_appdata.join(format!("{APP_NAME}-data")) }
    }
    pub fn desktop_dir(&self) -> PathBuf {
        if let Some(p) = &self.desktop_dir_override { return p.clone(); }
        if self.kind.is_machine() { self.roots.public.join("Desktop") } else { self.roots.userprofile.join("Desktop") }
    }
    pub fn start_menu_dir(&self) -> PathBuf {
        if let Some(p) = &self.start_menu_override { return p.clone(); }
        if self.kind.is_machine() {
            self.roots.program_data.join("Microsoft/Windows/Start Menu/Programs")
        } else {
            self.roots.appdata.join("Microsoft/Windows/Start Menu/Programs")
        }
    }
    pub fn uninstall_key(&self) -> String {
        let hive = if self.kind.is_machine() { "HKLM" } else { "HKCU" };
        format!("{hive}\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{UNINSTALL_KEY}")
    }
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
    let script = "@echo off\r\nping -n 2 127.0.0.1 >nul\r\nfor /L %%i in (1,1,30) do (\r\n  if not exist \"%~1\" goto :eof\r\n  rd /s /q \"%~1\" >nul 2>nul\r\n  ping -n 1 127.0.0.1 >nul\r\n)\r\n";
    let path = std::env::temp_dir().join(format!("alicat-self-delete-{}.cmd", std::process::id()));
    { let mut f = fs::File::create(&path)?; f.write_all(script.as_bytes())?; }
    let mut cmd = Command::new("cmd.exe");
    cmd.args(["/c", &path.to_string_lossy(), &install_dir.to_string_lossy()]);
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x08000000);
    }
    cmd.spawn()?;
    Ok(())
}
