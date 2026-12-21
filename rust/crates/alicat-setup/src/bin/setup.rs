//! Alicat Manifold Vision setup.exe (Rust rewrite): silent install + JSON report.
//! The egui wizard window is the next P5 step; without --silent the CLI reports rc 2.

// Windowed release build: the installer wizard must not open a console window next to it.
// Redirected stdout still works for the silent CLI and the JSON report is also written to --output.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use alicat_setup::installer::{self, DryRun, InstallPlan, RealEffects, Scope, ScopeKind, SideEffects, UninstallPlan};
use clap::Parser;
use std::path::PathBuf;

#[derive(Debug, Parser)]
#[command(name = "AlicatFlowConsole-Setup", version = alicat_core::APP_VERSION)]
struct Args {
    /// Run the uninstaller instead of the installer.
    #[arg(long)] uninstall: bool,
    /// No user interface.
    #[arg(long)] silent: bool,
    /// Install scope: user or machine.
    #[arg(long)] scope: Option<String>,
    /// Install directory.
    #[arg(long, default_value = "")] dir: String,
    #[arg(long)] no_shortcuts: bool,
    #[arg(long)] no_cert: bool,
    #[arg(long)] remove_data: bool,
    /// Write the JSON result here.
    #[arg(long, default_value = "")] output: String,
    /// Record side effects instead of performing them.
    #[arg(long)] dry_side_effects: bool,
    /// Explicit payload archive (cargo run / tests).
    #[arg(long)] payload: Option<PathBuf>,
    /// Pack a finished application tree into payload.zip instead of installing.
    #[arg(long)] pack_payload: Option<PathBuf>,
}

fn parse_scope(value: Option<&str>) -> Result<ScopeKind, String> {
    match value { Some("user") => Ok(ScopeKind::User), Some("machine") => Ok(ScopeKind::Machine), Some(other) => Err(format!("未知 scope：{other}")), None => Ok(ScopeKind::User) }
}

fn write_output(text: &str, output: &str) {
    if output.is_empty() { return; }
    if let Some(parent) = std::path::Path::new(output).parent() { if !parent.as_os_str().is_empty() { let _ = std::fs::create_dir_all(parent); } }
    let _ = std::fs::write(output, text);
}

fn main() {
    let args = Args::parse();
    let dry = args.dry_side_effects;
    let mut dry_effects = DryRun::default();
    let mut real_effects = RealEffects;
    let effects: &mut dyn SideEffects = if dry { &mut dry_effects } else { &mut real_effects };
    let code = run(&args, effects);
    std::process::exit(code);
}

fn run(args: &Args, effects: &mut dyn SideEffects) -> i32 {
    if let Some(source) = &args.pack_payload {
        if args.output.is_empty() { eprintln!("请用 --output 指定 payload.zip 路径"); return 2; }
        return match installer::pack_payload(source, std::path::Path::new(&args.output)) {
            Ok(n) => { println!("已打包 payload：{n} 个文件 → {}", args.output); 0 }
            Err(e) => { eprintln!("打包失败：{e}"); 1 }
        };
    }
    if args.uninstall {
        let scope_kind = match parse_scope(args.scope.as_deref()) { Ok(k) => k, Err(e) => { eprintln!("{e}"); return 2; } };
        // Python __main__._install_dir_from_registry: no --dir -> InstallLocation from the
        // uninstall entry (HKCU first, then HKLM).
        let install_dir = if args.dir.is_empty() {
            match installer::registry_install_dir() {
                Some(dir) => dir,
                None => { eprintln!("找不到已安装的 AlicatFlowConsole。"); return 1; }
            }
        } else { PathBuf::from(&args.dir) };
        if !install_dir.exists() { eprintln!("找不到已安装的 AlicatFlowConsole。"); return 1; }
        let kind = if args.scope.is_none() { installer::installed_scope(&install_dir) } else { scope_kind };
        let scope = Scope::detect(kind);
        if !args.silent {
            return alicat_setup::wizard::launch(alicat_setup::wizard::Mode::Uninstall { install_dir }, &installer::app_version(), args.dry_side_effects, None);
        }
        let mut plan = UninstallPlan::new(install_dir.clone(), scope);
        plan.remove_data = args.remove_data; plan.trust_certificate = !args.no_cert;
        let mut noop = |_v: u32, _t: &str| {};
        let mut result = installer::uninstall(&mut plan, effects, &mut noop);
        result["notes"] = serde_json::json!(plan.notes);
        let text = serde_json::to_string_pretty(&result).unwrap_or_default();
        write_output(&text, &args.output);
        println!("{}", serde_json::to_string(&result).unwrap_or_default());
        if !args.dry_side_effects {
            if let Err(e) = installer::schedule_self_delete(&install_dir) {
                eprintln!("警告：无法安排删除安装目录（{}）：{e}", install_dir.display());
            }
        }
        return 0;
    }
    if !args.silent {
        return alicat_setup::wizard::launch(alicat_setup::wizard::Mode::Install, &installer::app_version(), args.dry_side_effects, args.payload.clone());
    }
    let scope_kind = match parse_scope(args.scope.as_deref()) { Ok(k) => k, Err(e) => { eprintln!("{e}"); return 2; } };
    let scope = Scope::detect(scope_kind);
    let target = if args.dir.is_empty() { None } else { Some(PathBuf::from(&args.dir)) };
    let mut plan = InstallPlan::new(scope).with_target(target);
    plan.desktop_shortcut = !args.no_shortcuts; plan.start_menu_shortcut = !args.no_shortcuts; plan.trust_certificate = !args.no_cert;
    let zip = match &args.payload { Some(p) => p.clone(), None => {
        let exe_dir = std::env::current_exe().ok().and_then(|p| p.parent().map(|d| d.to_path_buf())).unwrap_or_else(|| PathBuf::from("."));
        match installer::payload_zip(&exe_dir) { Ok(p) => p, Err(e) => { eprintln!("{e}"); return 1; } }
    } };
    let mut noop = |_v: u32, _t: &str| {};
    match installer::install(&plan, &zip, effects, &mut noop) {
        Ok(result) => {
            let text = serde_json::to_string_pretty(&result).unwrap_or_default();
            write_output(&text, &args.output);
            println!("{}", serde_json::to_string(&result).unwrap_or_default());
            0
        }
        Err(e) => { eprintln!("安装失败：{e}"); 1 }
    }
}
