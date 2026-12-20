//! AlicatFlowConsole-uninstall.exe (Rust rewrite): silent uninstall; UI comes with the shared wizard.

// Windowed release build: no console window next to the uninstaller wizard / explorer launch.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use clap::Parser;
use std::path::PathBuf;

#[derive(Debug, Parser)]
#[command(name = "AlicatFlowConsole-uninstall", version = alicat_core::APP_VERSION)]
struct Args {
    #[arg(long)] silent: bool,
    #[arg(long)] remove_data: bool,
    #[arg(long)] no_cert: bool,
    #[arg(long, default_value = "")] dir: String,
    #[arg(long, default_value = "")] output: String,
    #[arg(long)] dry_side_effects: bool,
}

fn main() {
    let args = Args::parse();
    let install_dir = if args.dir.is_empty() {
        std::env::current_exe().ok().and_then(|p| p.parent().map(|d| d.to_path_buf())).unwrap_or_else(|| PathBuf::from("."))
    } else { PathBuf::from(&args.dir) };
    if !install_dir.exists() { eprintln!("找不到已安装的 AlicatFlowConsole。"); std::process::exit(1); }
    if !args.silent {
        std::process::exit(alicat_setup::wizard::launch(alicat_setup::wizard::Mode::Uninstall { install_dir }, &alicat_setup::installer::app_version(), args.dry_side_effects, None));
    }
    if !install_dir.exists() { eprintln!("找不到已安装的 AlicatFlowConsole。"); std::process::exit(1); }
    let kind = alicat_setup::installer::installed_scope(&install_dir);
    let scope = alicat_setup::installer::Scope::detect(kind);
    let mut plan = alicat_setup::installer::UninstallPlan::new(install_dir.clone(), scope);
    plan.remove_data = args.remove_data; plan.trust_certificate = !args.no_cert;
    let mut dry = alicat_setup::installer::DryRun::default();
    let mut real = alicat_setup::installer::RealEffects;
    let effects: &mut dyn alicat_setup::installer::SideEffects = if args.dry_side_effects { &mut dry } else { &mut real };
    let mut noop = |_v: u32, _t: &str| {};
    let mut result = alicat_setup::installer::uninstall(&mut plan, effects, &mut noop);
    result["notes"] = serde_json::json!(plan.notes);
    let text = serde_json::to_string_pretty(&result).unwrap_or_default();
    if !args.output.is_empty() { let _ = std::fs::write(&args.output, &text); }
    println!("{}", serde_json::to_string(&result).unwrap_or_default());
    // The running uninstaller cannot delete itself: hand the install tree to a detached cmd that
    // waits for this process to exit (skipped for dry runs, which must not touch anything).
    if !args.dry_side_effects {
        if let Err(e) = alicat_setup::installer::schedule_self_delete(&install_dir) {
            eprintln!("警告：无法安排删除安装目录（{}）：{e}", install_dir.display());
        }
    }
}
