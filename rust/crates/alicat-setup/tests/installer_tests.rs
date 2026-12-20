//! Installer / uninstaller contract tests (pure filesystem + dry-run side effects).

use alicat_setup::installer::*;
use std::io::Write;
use std::path::{Path, PathBuf};

fn tmp(tag: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("alicat-setup-{tag}-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    dir
}

fn roots(base: &Path) -> Roots {
    Roots {
        local_appdata: base.join("Local"), program_files: base.join("PF"), program_data: base.join("PD"),
        userprofile: base.join("User"), appdata: base.join("AppData"), public: base.join("Public"),
    }
}

fn make_payload(path: &Path, with_certs: bool) {
    let file = std::fs::File::create(path).unwrap();
    let mut zip = zip::ZipWriter::new(file);
    let opts = || zip::write::SimpleFileOptions::default().compression_method(zip::CompressionMethod::Deflated).unix_permissions(0o755);
    for (name, data) in [("AlicatFlowConsole.exe", &b"MZfake"[..]), ("_internal/runtime.txt", &b"stub runtime"[..])] {
        zip.start_file(name, opts()).unwrap();
        zip.write_all(data).unwrap();
    }
    if with_certs {
        for (name, data) in [("_internal/assets/alicat-root.cer", &b"root cert"[..]), ("_internal/assets/alicat-codesign.cer", &b"leaf cert"[..])] {
            zip.start_file(name, opts()).unwrap();
            zip.write_all(data).unwrap();
        }
    }
    zip.finish().unwrap();
}

#[test]
fn scope_paths_user_and_machine() {
    let base = tmp("paths");
    let user = Scope::with_roots(ScopeKind::User, roots(&base));
    assert_eq!(user.default_dir(), base.join("Local/Programs/Alicat Manifold Vision"));
    assert_eq!(user.data_dir(), base.join("Local/AlicatFlowConsole-data"));
    assert_eq!(user.desktop_dir(), base.join("User/Desktop"));
    assert_eq!(user.start_menu_dir(), base.join("AppData/Microsoft/Windows/Start Menu/Programs"));
    assert_eq!(user.uninstall_key(), "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AlicatFlowConsole");
    assert_eq!(user.cert_store_root(), "CurrentUser");
    let machine = Scope::with_roots(ScopeKind::Machine, roots(&base));
    assert_eq!(machine.default_dir(), base.join("PF/Alicat Manifold Vision"));
    assert_eq!(machine.data_dir(), base.join("PD/AlicatFlowConsole"));
    assert_eq!(machine.desktop_dir(), base.join("Public/Desktop"));
    assert_eq!(machine.uninstall_key(), "HKLM\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AlicatFlowConsole");
    assert_eq!(machine.cert_store_root(), "LocalMachine");
    assert_eq!(ScopeKind::from_key("machine"), ScopeKind::Machine);
    assert_eq!(ScopeKind::from_key("anything-else"), ScopeKind::User);
    let _ = std::fs::remove_dir_all(&base);
}

#[test]
fn install_extracts_payload_writes_pointer_entry_and_dry_run_effects() {
    let base = tmp("install");
    let scope = Scope::with_roots(ScopeKind::User, roots(&base));
    let zip_path = base.join("payload.zip");
    make_payload(&zip_path, true);
    let target = base.join("Program/Alicat Manifold Vision");
    let plan = InstallPlan::new(scope.clone()).with_target(Some(target.clone()));
    let mut effects = DryRun::default();
    let mut progress: Vec<(u32, String)> = Vec::new();
    let result = install(&plan, &zip_path, &mut effects, &mut |v, t| progress.push((v, t.to_string()))).unwrap();
    assert!(target.join("AlicatFlowConsole.exe").exists());
    assert_eq!(std::fs::read_to_string(target.join("_internal/runtime.txt")).unwrap(), "stub runtime");
    assert!(target.join("_internal/assets/alicat-root.cer").exists());
    assert_eq!(std::fs::read_to_string(target.join("data-path.txt")).unwrap(), scope.data_dir().to_string_lossy());
    assert!(target.join("install.json").exists());
    assert_eq!(result["data_dir_writable"], true);
    assert_eq!(result["scope"], "user");
    let steps: Vec<String> = result["steps"].as_array().unwrap().iter().map(|v| v.as_str().unwrap().to_string()).collect();
    for want in ["payload", "data-pointer", "desktop-shortcut", "start-menu-shortcut", "certificate", "registry"] {
        assert!(steps.contains(&want.to_string()), "missing step {want} in {steps:?}");
    }
    assert_eq!(result["uninstall_entry"]["DisplayName"], "Alicat Manifold Vision");
    assert_eq!(result["uninstall_entry"]["DisplayVersion"], "0.4.0");
    assert_eq!(result["uninstall_entry"]["Publisher"], "Alicat Lab");
    assert_eq!(result["uninstall_entry"]["InstallLocation"], target.to_string_lossy().as_ref());
    assert!(result["uninstall_entry"]["UninstallString"].as_str().unwrap().contains("AlicatFlowConsole-uninstall.exe"));
    assert_eq!(result["root_thumbprint"], "DRY-CurrentUser-Root");
    assert_eq!(result["leaf_thumbprint"], "DRY-CurrentUser-TrustedPublisher");
    let rec = &effects.recorded;
    assert!(rec.contains(&format!("shortcut:{}", scope.desktop_dir().join(format!("{DISPLAY_NAME}.lnk")).display())), "{rec:?}");
    assert!(rec.contains(&format!("shortcut:{}", scope.start_menu_dir().join(DISPLAY_NAME).join(format!("{DISPLAY_NAME}.lnk")).display())), "{rec:?}");
    assert!(rec.contains(&format!("registry:{}", scope.uninstall_key())), "{rec:?}");
    assert_eq!(rec.iter().filter(|r| *r == "certificates:CurrentUser").count(), 2, "{rec:?}");
    assert!(progress.iter().any(|(v, _)| *v == 100));
    // saved install.json carries the same steps
    let saved: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(target.join("install.json")).unwrap()).unwrap();
    assert_eq!(saved["steps"], result["steps"]);
    let _ = std::fs::remove_dir_all(&base);
}

#[test]
fn install_refuses_a_foreign_non_empty_directory() {
    let base = tmp("foreign");
    let scope = Scope::with_roots(ScopeKind::User, roots(&base));
    let zip_path = base.join("payload.zip");
    make_payload(&zip_path, false);
    let target = base.join("junk");
    std::fs::create_dir_all(&target).unwrap();
    std::fs::write(target.join("someone-elses.txt"), "x").unwrap();
    let plan = InstallPlan::new(scope).with_target(Some(target));
    let mut effects = DryRun::default();
    let err = install(&plan, &zip_path, &mut effects, &mut |_, _| {}).unwrap_err();
    assert!(err.contains("目标目录非空且不是本软件的安装位置"), "{err}");
    let _ = std::fs::remove_dir_all(&base);
}

#[test]
fn data_directory_falls_back_under_target_when_preferred_is_unwritable() {
    let base = tmp("fallback");
    let mut r = roots(&base);
    let blocker = base.join("blocker");
    std::fs::write(&blocker, "not a directory").unwrap();
    r.local_appdata = blocker;
    let scope = Scope::with_roots(ScopeKind::User, r);
    assert_eq!(scope.data_dir(), base.join("blocker/AlicatFlowConsole-data"));
    let target = base.join("install");
    let (dir, writable) = data_directory(&target, &scope);
    assert!(!writable);
    assert_eq!(dir, target.join("data"));
    assert!(dir.is_dir());
    let _ = std::fs::remove_dir_all(&base);
}

#[test]
fn uninstall_removes_shortcuts_registry_files_and_keeps_or_removes_data() {
    let base = tmp("uninstall");
    let scope = Scope::with_roots(ScopeKind::User, roots(&base));
    let zip_path = base.join("payload.zip");
    make_payload(&zip_path, true);
    let target = base.join("Program/Alicat Manifold Vision");
    let plan = InstallPlan::new(scope.clone()).with_target(Some(target.clone()));
    let mut effects = DryRun::default();
    install(&plan, &zip_path, &mut effects, &mut |_, _| {}).unwrap();
    // the real installer would ship the uninstaller inside the payload
    std::fs::write(target.join(UNINSTALLER_NAME), b"MZuninstall").unwrap();
    // shortcut files exist on disk (dry-run only recorded their creation)
    let links = [
        scope.desktop_dir().join(format!("{DISPLAY_NAME}.lnk")),
        scope.start_menu_dir().join(DISPLAY_NAME).join(format!("{DISPLAY_NAME}.lnk")),
        scope.start_menu_dir().join(DISPLAY_NAME).join(format!("卸载 {DISPLAY_NAME}.lnk")),
    ];
    for link in &links { std::fs::create_dir_all(link.parent().unwrap()).unwrap(); std::fs::write(link, "lnk").unwrap(); }
    let data_dir = scope.data_dir();
    assert!(data_dir.is_dir());

    // default: keep user data
    let mut uplan = UninstallPlan::new(target.clone(), scope.clone());
    let mut ueffects = DryRun::default();
    let result = uninstall(&mut uplan, &mut ueffects, &mut |_, _| {});
    let steps: Vec<String> = result["steps"].as_array().unwrap().iter().map(|v| v.as_str().unwrap().to_string()).collect();
    for want in ["shortcuts", "certificates", "registry", "program-files"] { assert!(steps.contains(&want.to_string()), "{steps:?}"); }
    assert!(!steps.contains(&"data".to_string()));
    assert!(uplan.notes.iter().any(|n| n.contains("已保留数据目录")), "{:?}", uplan.notes);
    assert!(data_dir.is_dir(), "data dir must be kept by default");
    assert!(target.join(UNINSTALLER_NAME).exists(), "uninstaller keeps itself for self-delete");
    assert!(!target.join("AlicatFlowConsole.exe").exists());
    assert!(!target.join("_internal").exists());
    // dry-run records the removals without touching the files themselves
    let rec = &ueffects.recorded;
    assert_eq!(rec.iter().filter(|r| r.starts_with("remove-shortcut:")).count(), 3, "{rec:?}");
    assert!(rec.contains(&format!("remove-shortcut:{}", links[0].display())), "{rec:?}");
    for link in &links { let _ = std::fs::remove_file(link); }
    assert!(rec.iter().any(|r| r.contains("remove-cert:Root:DRY-CurrentUser-Root")), "{rec:?}");
    assert!(rec.iter().any(|r| r.contains("remove-cert:TrustedPublisher:DRY-CurrentUser-TrustedPublisher")), "{rec:?}");
    assert!(rec.contains(&format!("remove-registry:{}", scope.uninstall_key())), "{rec:?}");

    // second install into the same (ours) target then uninstall with remove_data=true
    std::fs::remove_file(target.join(UNINSTALLER_NAME)).unwrap();
    std::fs::remove_dir_all(&target).unwrap();
    let mut effects2 = DryRun::default();
    install(&plan, &zip_path, &mut effects2, &mut |_, _| {}).unwrap();
    let mut uplan2 = UninstallPlan::new(target.clone(), scope.clone());
    uplan2.remove_data = true;
    let result2 = uninstall(&mut uplan2, &mut DryRun::default(), &mut |_, _| {});
    let steps2: Vec<String> = result2["steps"].as_array().unwrap().iter().map(|v| v.as_str().unwrap().to_string()).collect();
    assert!(steps2.contains(&"data".to_string()), "{steps2:?}");
    assert!(!data_dir.exists(), "remove_data must delete the data directory");
    let _ = std::fs::remove_dir_all(&base);
}

#[test]
fn silent_cli_install_and_uninstall_report_json_with_dry_run_effects() {
    let base = tmp("cli");
    let zip_path = base.join("payload.zip");
    make_payload(&zip_path, true);
    let target = base.join("Program/Alicat Manifold Vision");
    let output = base.join("install-result.json");
    let setup_exe = env!("CARGO_BIN_EXE_setup");
    let child_env = |cmd: &mut std::process::Command| {
        cmd.env("LOCALAPPDATA", base.join("Local")).env("USERPROFILE", base.join("User"))
            .env("APPDATA", base.join("AppData")).env("ProgramFiles", base.join("PF"))
            .env("ProgramData", base.join("PD")).env("PUBLIC", base.join("Public"));
    };
    let mut cmd = std::process::Command::new(setup_exe);
    child_env(&mut cmd);
    cmd.args(["--silent", "--scope", "user", "--dir", target.to_str().unwrap(), "--output", output.to_str().unwrap(),
        "--dry-side-effects", "--payload", zip_path.to_str().unwrap()]);
    let out = cmd.output().unwrap();
    assert!(out.status.success(), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let printed: serde_json::Value = serde_json::from_slice(&out.stdout).unwrap();
    let saved: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&output).unwrap()).unwrap();
    assert_eq!(printed, saved);
    assert_eq!(saved["target"], target.to_string_lossy().as_ref());
    assert_eq!(saved["data_dir"], base.join("Local").join(format!("{APP_NAME}-data")).to_string_lossy().as_ref());
    let steps: Vec<String> = saved["steps"].as_array().unwrap().iter().map(|v| v.as_str().unwrap().to_string()).collect();
    assert!(steps.contains(&"payload".to_string()) && steps.contains(&"registry".to_string()), "{steps:?}");
    assert!(target.join("AlicatFlowConsole.exe").exists());

    // silent uninstall through the same entry point
    let un_output = base.join("uninstall-result.json");
    let mut cmd = std::process::Command::new(setup_exe);
    child_env(&mut cmd);
    cmd.args(["--silent", "--uninstall", "--dir", target.to_str().unwrap(), "--output", un_output.to_str().unwrap(), "--dry-side-effects"]);
    let out = cmd.output().unwrap();
    assert!(out.status.success(), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    let un: serde_json::Value = serde_json::from_str(&std::fs::read_to_string(&un_output).unwrap()).unwrap();
    let notes: Vec<String> = un["notes"].as_array().unwrap().iter().map(|v| v.as_str().unwrap().to_string()).collect();
    assert!(notes.iter().any(|n| n.contains("已保留数据目录")), "{notes:?}");
    assert!(!target.join("AlicatFlowConsole.exe").exists());
    assert!(base.join("Local/AlicatFlowConsole-data").is_dir());
    let _ = std::fs::remove_dir_all(&base);
}

#[test]
fn pack_payload_builds_a_zip_that_install_extracts() {
    let base = tmp("pack");
    let src = base.join("app");
    std::fs::create_dir_all(src.join("_internal/assets")).unwrap();
    std::fs::write(src.join("AlicatFlowConsole.exe"), b"MZfake").unwrap();
    std::fs::write(src.join("_internal/runtime.txt"), b"stub runtime").unwrap();
    std::fs::write(src.join("_internal/assets/alicat-root.cer"), b"root cert").unwrap();
    std::fs::write(src.join("_internal/assets/alicat-codesign.cer"), b"leaf cert").unwrap();
    let zip_path = base.join("out/payload.zip");
    let count = pack_payload(&src, &zip_path).unwrap();
    assert_eq!(count, 4);
    assert!(zip_path.exists() && std::fs::metadata(&zip_path).unwrap().len() > 100);
    // the archive unpacks cleanly through install() and yields the shortcut/certificate steps
    let scope = Scope::with_roots(ScopeKind::User, roots(&base));
    let target = base.join("Program/Alicat Manifold Vision");
    let plan = InstallPlan::new(scope).with_target(Some(target.clone()));
    let mut effects = DryRun::default();
    let result = install(&plan, &zip_path, &mut effects, &mut |_, _| {}).unwrap();
    let steps: Vec<String> = result["steps"].as_array().unwrap().iter().map(|v| v.as_str().unwrap().to_string()).collect();
    assert!(steps.contains(&"payload".to_string()) && steps.contains(&"certificate".to_string()), "{steps:?}");
    assert_eq!(std::fs::read_to_string(target.join("_internal/runtime.txt")).unwrap(), "stub runtime");
    assert_eq!(std::fs::read_to_string(target.join("AlicatFlowConsole.exe")).unwrap(), "MZfake");
    // empty or missing source directories are refused
    let empty = base.join("empty"); std::fs::create_dir_all(&empty).unwrap();
    assert!(pack_payload(&empty, &base.join("empty.zip")).unwrap_err().contains("源目录为空"));
    assert!(pack_payload(&base.join("missing"), &base.join("missing.zip")).is_err());
    // CLI: setup --pack-payload <src> --output <zip>
    let out = std::process::Command::new(env!("CARGO_BIN_EXE_setup")).args(["--pack-payload", src.to_str().unwrap(), "--output", zip_path.to_str().unwrap()]).output().unwrap();
    assert!(out.status.success(), "stderr: {}", String::from_utf8_lossy(&out.stderr));
    assert!(String::from_utf8_lossy(&out.stdout).contains("4 个文件"));
    let missing_out = std::process::Command::new(env!("CARGO_BIN_EXE_setup")).args(["--pack-payload", src.to_str().unwrap()]).output().unwrap();
    assert_eq!(missing_out.status.code(), Some(2));
    let _ = std::fs::remove_dir_all(&base);
}
