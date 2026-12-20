//! Real-machine regression (ustc-mw, 2026-12-20): uninstalling left AlicatFlowConsole-uninstall.exe
//! and the install directory behind because nothing scheduled the self-delete after exit.

use alicat_setup::installer;

#[test]
fn schedule_self_delete_removes_a_tree_after_a_short_delay() {
    let base = std::env::temp_dir().join(format!("alicat-sd-test-{}", std::process::id()));
    let tree = base.join("Alicat Manifold Vision");
    let sub = tree.join("_internal").join("assets");
    std::fs::create_dir_all(&sub).unwrap();
    std::fs::write(sub.join("x.bin"), b"hello").unwrap();
    std::fs::write(tree.join("AlicatFlowConsole-uninstall.exe"), b"fake").unwrap();
    installer::schedule_self_delete(&tree).expect("spawn the detached cleanup script");
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(20);
    while tree.exists() && std::time::Instant::now() < deadline {
        std::thread::sleep(std::time::Duration::from_millis(200));
    }
    let gone = !tree.exists();
    let _ = std::fs::remove_dir_all(&base);
    assert!(gone, "install tree should be removed by the detached cleanup script: {}", tree.display());
}
