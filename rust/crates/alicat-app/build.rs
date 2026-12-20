//! Embeds the application icon and VERSIONINFO into the Windows executable (Explorer, shortcuts and
//! the taskbar read the icon resource from the PE file). Uses rc.exe from the Windows SDK when it is
//! available; without it the build still succeeds and only the resource is skipped.

use std::path::PathBuf;
use std::process::Command;

fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=../../../assets/alicat.ico");
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows") { return; }
    let manifest = PathBuf::from(std::env::var("CARGO_MANIFEST_DIR").unwrap_or_default());
    let ico = manifest.join("../../../assets/alicat.ico");
    if !ico.is_file() { println!("cargo:warning=assets/alicat.ico not found; app icon resource skipped"); return; }
    let Some(rc) = find_rc() else {
        println!("cargo:warning=rc.exe (Windows SDK) not found; building without the embedded icon/version resource");
        return;
    };
    let out = PathBuf::from(std::env::var("OUT_DIR").unwrap_or_default());
    let ver = std::env::var("CARGO_PKG_VERSION").unwrap_or_else(|_| "0.4.0".to_string());
    let nums: Vec<u32> = ver.split(|c: char| !c.is_ascii_digit()).filter(|s| !s.is_empty()).take(4).map(|s| s.parse().unwrap_or(0)).collect();
    let mut q = [0u32; 4];
    for (i, n) in nums.iter().enumerate() { q[i] = *n; }
    // rc.exe interprets backslash sequences in quoted paths (\a, \b, \r ...): use forward slashes
    let ico_s = ico.to_string_lossy().replace('\\', "/");
    let template = r#"1 ICON "@@ICO@@"
1 VERSIONINFO
FILEVERSION @@QUAD@@
PRODUCTVERSION @@QUAD@@
FILEOS 0x40004
FILETYPE 0x1
BEGIN
  BLOCK "StringFileInfo"
  BEGIN
    BLOCK "040904B0"
    BEGIN
      VALUE "CompanyName", "Alicat Scientific\0"
      VALUE "FileDescription", "Alicat Manifold Vision\0"
      VALUE "FileVersion", "@@VER@@\0"
      VALUE "InternalName", "AlicatFlowConsole\0"
      VALUE "OriginalFilename", "AlicatFlowConsole.exe\0"
      VALUE "ProductName", "Alicat Manifold Vision\0"
      VALUE "ProductVersion", "@@VER@@\0"
    END
  END
  BLOCK "VarFileInfo"
  BEGIN
    VALUE "Translation", 0x409, 1200
  END
END
"#;
    let text = template
        .replace("@@ICO@@", &ico_s)
        .replace("@@QUAD@@", &format!("{},{},{},{}", q[0], q[1], q[2], q[3]))
        .replace("@@VER@@", &ver);
    let rc_file = out.join("app_resources.rc");
    let res = out.join("app_resources.res");
    if std::fs::write(&rc_file, text).is_err() { return; }
    match Command::new(&rc).args(["/nologo", "/fo"]).arg(&res).arg(&rc_file).status() {
        Ok(st) if st.success() => println!("cargo:rustc-link-arg-bins={}", res.display()),
        Ok(st) => println!("cargo:warning=rc.exe failed ({st}); building without the embedded icon/version resource"),
        Err(e) => println!("cargo:warning=rc.exe could not run ({e}); building without the embedded icon/version resource"),
    }
}

/// rc.exe from PATH / the RC env var, else the newest x64 Windows SDK under Program Files (x86).
fn find_rc() -> Option<PathBuf> {
    if let Ok(p) = std::env::var("RC") { let pb = PathBuf::from(p); if pb.is_file() { return Some(pb); } }
    let kits = PathBuf::from(r"C:\Program Files (x86)\Windows Kits\10\bin");
    let mut versions: Vec<(Vec<u32>, PathBuf)> = Vec::new();
    if let Ok(rd) = std::fs::read_dir(&kits) {
        for ent in rd.flatten() {
            let cand = ent.path().join("x64").join("rc.exe");
            if cand.is_file() {
                let name = ent.file_name().to_string_lossy().to_string();
                let key: Vec<u32> = name.split('.').map(|s| s.parse().unwrap_or(0)).collect();
                versions.push((key, cand));
            }
        }
    }
    versions.sort();
    versions.pop().map(|(_, p)| p)
}
