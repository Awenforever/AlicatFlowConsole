//! Wizard snapshots (egui_kittest wgpu offscreen) and a threaded install/uninstall flow test.

use alicat_setup::installer::*;
use alicat_setup::wizard::{render_offscreen, Mode, Step, Wizard, UNINSTALL_H, WIN_H, WIN_W};
use std::io::Write;
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

static RENDER_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());

fn worktree() -> PathBuf { PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../..") }

fn out_dir() -> PathBuf {
    let dir = std::env::var("ALICAT_RUST_SNAPSHOT_DIR").map(PathBuf::from).unwrap_or_else(|_| worktree().join("rust/target/ui-snapshots"));
    std::fs::create_dir_all(&dir).unwrap();
    dir
}

fn tmp(tag: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("alicat-wizard-{tag}-{}-{}", std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_nanos()));
    std::fs::create_dir_all(&dir).unwrap();
    dir
}

fn save(wizard: Wizard, name: &str, height: f32) -> PathBuf {
    let _guard = RENDER_LOCK.lock().unwrap_or_else(|e| e.into_inner());
    let image = render_offscreen(wizard, WIN_W, height).expect("wgpu render");
    assert_eq!(image.dimensions(), (WIN_W as u32, height as u32));
    let path = out_dir().join(name);
    image.save(&path).expect("save png");
    path
}

fn make_payload(path: &Path) {
    let file = std::fs::File::create(path).unwrap();
    let mut zip = zip::ZipWriter::new(file);
    let opts = || zip::write::SimpleFileOptions::default().compression_method(zip::CompressionMethod::Deflated);
    for (name, data) in [("AlicatFlowConsole.exe", &b"MZfake"[..]), ("_internal/runtime.txt", &b"stub"[..])] {
        zip.start_file(name, opts()).unwrap();
        zip.write_all(data).unwrap();
    }
    zip.finish().unwrap();
}

fn roots(base: &Path) -> Roots {
    Roots { local_appdata: base.join("Local"), program_files: base.join("PF"), program_data: base.join("PD"),
        userprofile: base.join("User"), appdata: base.join("AppData"), public: base.join("Public") }
}

#[test]
fn wizard_snapshots_welcome_progress_done_and_uninstall_confirm() {
    let welcome = Wizard::new(Mode::Install, "0.4.0", true);
    let path = save(welcome, "ui_setup_welcome.png", WIN_H);
    assert!(std::fs::metadata(&path).unwrap().len() > 8_000);

    let mut progress = Wizard::new(Mode::Install, "0.4.0", true);
    progress.step = Step::Progress;
    progress.progress = 46;
    progress.progress_text = "正在展开文件 12/40".into();
    let path = save(progress, "ui_setup_progress.png", WIN_H);
    assert!(std::fs::metadata(&path).unwrap().len() > 5_000);

    let mut done = Wizard::new(Mode::Install, "0.4.0", true);
    done.step = Step::Done;
    done.progress = 100;
    done.result = Some(serde_json::json!({"steps": ["payload"]}));
    let path = save(done, "ui_setup_done.png", WIN_H);
    assert!(std::fs::metadata(&path).unwrap().len() > 5_000);

    let uninstall = Wizard::new(Mode::Uninstall { install_dir: PathBuf::from("C:/Program Files/Alicat Manifold Vision") }, "0.4.0", true);
    let path = save(uninstall, "ui_uninstall_confirm.png", UNINSTALL_H);
    assert!(std::fs::metadata(&path).unwrap().len() > 6_000);
}

#[test]
fn wizard_install_then_uninstall_flow_with_dry_run() {
    let base = tmp("flow");
    let scope = Scope::with_roots(ScopeKind::User, roots(&base));
    let zip = base.join("payload.zip");
    make_payload(&zip);
    let target = base.join("Program/Alicat Manifold Vision");
    let mut w = Wizard::new(Mode::Install, "0.4.0", true).with_scope(scope.clone(), target.clone(), Some(zip));
    assert_eq!(w.step, Step::Welcome);
    w.advance();
    let deadline = Instant::now() + Duration::from_secs(15);
    while w.step == Step::Progress && Instant::now() < deadline { w.pump(); std::thread::sleep(Duration::from_millis(10)); }
    w.pump();
    assert_eq!(w.step, Step::Done, "wizard did not finish: {:?} {:?}", w.step, w.error);
    let result = w.result.clone().unwrap();
    let steps: Vec<String> = result["steps"].as_array().unwrap().iter().map(|v| v.as_str().unwrap().to_string()).collect();
    for want in ["payload", "data-pointer", "desktop-shortcut", "start-menu-shortcut", "registry"] { assert!(steps.contains(&want.to_string()), "{steps:?}"); }
    assert!(target.join("AlicatFlowConsole.exe").exists());
    assert!(!steps.contains(&"certificate".to_string()), "the wizard does not trust certificates (trust_certificate=false)");
    let data_dir = scope.data_dir();
    assert_eq!(std::fs::read_to_string(target.join("data-path.txt")).unwrap(), data_dir.to_string_lossy());
    // uninstaller exists inside the install dir (in reality shipped with the payload)
    std::fs::write(target.join(UNINSTALLER_NAME), b"MZuninstall").unwrap();

    let mut u = Wizard::new(Mode::Uninstall { install_dir: target.clone() }, "0.4.0", true).with_scope(scope.clone(), target.clone(), None);
    assert_eq!(u.step, Step::Welcome);
    assert!(u.is_uninstall());
    u.advance();
    let deadline = Instant::now() + Duration::from_secs(15);
    while u.step == Step::Progress && Instant::now() < deadline { u.pump(); std::thread::sleep(Duration::from_millis(10)); }
    u.pump();
    assert_eq!(u.step, Step::Done, "uninstall wizard did not finish: {:?} {:?}", u.step, u.error);
    let ures = u.result.clone().unwrap();
    let usteps: Vec<String> = ures["steps"].as_array().unwrap().iter().map(|v| v.as_str().unwrap().to_string()).collect();
    assert!(usteps.contains(&"program-files".to_string()), "{usteps:?}");
    assert!(!usteps.contains(&"data".to_string()));
    assert!(u.notes.iter().any(|n| n.contains("已保留数据目录")), "{:?}", u.notes);
    assert!(data_dir.is_dir());
    assert!(!target.join("AlicatFlowConsole.exe").exists());
    let _ = std::fs::remove_dir_all(&base);
}

#[test]
fn finish_launches_the_installed_app_only_for_a_real_ticked_install() {
    let base = tmp("launch");
    let scope = Scope::with_roots(ScopeKind::User, roots(&base));
    let target = base.join("Program/Alicat Manifold Vision");
    std::fs::create_dir_all(&target).unwrap();
    // where.exe copied under the app's exe name: spawning it with no arguments prints usage and exits,
    // so take_launch() can be observed without starting the real console.
    let probe = PathBuf::from(std::env::var_os("SystemRoot").unwrap_or_else(|| "C:/Windows".into())).join("System32/where.exe");
    if !probe.exists() { let _ = std::fs::remove_dir_all(&base); return; }
    std::fs::copy(&probe, target.join(EXE_NAME)).unwrap();
    let result = serde_json::json!({ "target": target.to_string_lossy() });

    // (a) real install, box ticked, target exists -> pending; 完成 (take_launch) starts it exactly once
    let mut w = Wizard::new(Mode::Install, "0.4.0", false).with_scope(scope.clone(), target.clone(), None);
    w.step = Step::Done; w.launch = true;
    assert!(w.install_done(&result));
    w.note_finished(&result);
    assert_eq!(w.pending_launch.as_deref(), Some(target.as_path()), "launch is deferred until 完成");
    let first = w.take_launch().expect("take_launch returns an outcome");
    let pid = match first { Ok(pid) => pid, Err(e) => panic!("spawn failed: {e}") };
    assert!(pid != 0);
    assert!(matches!(w.launch_result, Some(Ok(p)) if p == pid));
    assert!(w.pending_launch.is_none());
    assert!(w.take_launch().is_none(), "the launch is taken only once");
    // let the probe process finish
    std::thread::sleep(Duration::from_millis(300));

    // (b) box unticked -> nothing to launch
    let mut off = Wizard::new(Mode::Install, "0.4.0", false).with_scope(scope.clone(), target.clone(), None);
    off.step = Step::Done; off.launch = false;
    off.note_finished(&result);
    assert!(off.pending_launch.is_none());
    assert!(off.take_launch().is_none());

    // (c) dry run never queues a launch even with the box ticked
    let mut dry = Wizard::new(Mode::Install, "0.4.0", true).with_scope(scope.clone(), target.clone(), None);
    dry.step = Step::Done; dry.launch = true;
    assert!(!dry.install_done(&result));
    dry.note_finished(&result);
    assert!(dry.pending_launch.is_none());

    // (d) uninstall completions never launch anything
    let mut un = Wizard::new(Mode::Uninstall { install_dir: target.clone() }, "0.4.0", false).with_scope(scope.clone(), target.clone(), None);
    un.step = Step::Done; un.launch = true;
    assert!(!un.install_done(&result));
    un.note_finished(&result);
    assert!(un.pending_launch.is_none());

    // (e) a ticked install whose target directory disappeared is not launched
    let mut gone = Wizard::new(Mode::Install, "0.4.0", false).with_scope(scope, target.clone(), None);
    gone.step = Step::Done; gone.launch = true;
    let missing = serde_json::json!({ "target": base.join("does-not-exist").to_string_lossy() });
    gone.note_finished(&missing);
    assert!(gone.pending_launch.is_none());
    let _ = std::fs::remove_dir_all(&base);
}
