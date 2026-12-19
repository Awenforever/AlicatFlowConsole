//! Gas names and ids, taken from FlowVision's own table.
//!
//! The vendored copy (resources/alicat_gases.json, 127 gases) is embedded.
//! When FlowVision is installed, its AlicatStandardGases.json is preferred,
//! exactly like the Python reference.

use serde::Deserialize;
use std::path::{Path, PathBuf};
use std::sync::{LazyLock, Mutex};

#[derive(Debug, Clone, Deserialize)]
struct Vendored {
    #[serde(default)]
    gases: Vec<GasEntry>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct GasEntry {
    #[serde(default)]
    pub id: Option<i64>,
    #[serde(default, rename = "short")]
    pub short: String,
    #[serde(default, rename = "long")]
    pub long: String,
}

struct Loaded {
    rows: Vec<GasEntry>,
    source: String,
}

static CACHE: LazyLock<Mutex<Option<Loaded>>> = LazyLock::new(|| Mutex::new(None));

const VENDORED_JSON: &str = include_str!("../resources/alicat_gases.json");

fn parse_flowvision(path: &Path) -> Vec<GasEntry> {
    let text = match std::fs::read_to_string(path) { Ok(t) => t, Err(_) => return Vec::new() };
    let text = text.trim_start_matches('\u{feff}');
    let data: serde_json::Value = match serde_json::from_str(text) { Ok(v) => v, Err(_) => return Vec::new() };
    let mut rows = Vec::new();
    if let Some(arr) = data.as_array() {
        for item in arr {
            let short = item.get("NameShort").and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
            if short.is_empty() { continue; }
            let long = item.get("NameLong").and_then(|v| v.as_str()).unwrap_or("").trim().to_string();
            let id = item.get("ID").and_then(|v| v.as_i64());
            rows.push(GasEntry { id, short, long: if long == "_" { String::new() } else { long } });
        }
    }
    rows
}

fn flowvision_files() -> Vec<PathBuf> {
    let mut candidates = Vec::new();
    let home = std::env::var_os("USERPROFILE").map(PathBuf::from).or_else(|| std::env::var_os("HOME").map(PathBuf::from));
    if let Some(home) = home {
        let docs = home.join("Documents");
        for base in [docs.join("Alicat_Scientific"), docs] {
            if let Ok(entries) = std::fs::read_dir(&base) {
                let mut folders: Vec<PathBuf> = entries.flatten()
                    .map(|e| e.path())
                    .filter(|p| p.file_name().and_then(|n| n.to_str()).map(|n| n.starts_with("FlowVision")).unwrap_or(false))
                    .collect();
                folders.sort();
                for folder in folders {
                    let path = folder.join("AlicatStandardGases.json");
                    if path.exists() { candidates.push(path); }
                }
            }
        }
    }
    for base in ["C:/Program Files (x86)/Alicat Scientific", "C:/Program Files/Alicat Scientific"] {
        let base = Path::new(base);
        if base.exists() {
            fn walk(dir: &Path, out: &mut Vec<PathBuf>) {
                if let Ok(entries) = std::fs::read_dir(dir) {
                    for entry in entries.flatten() {
                        let p = entry.path();
                        if p.is_dir() { walk(&p, out); }
                        else if p.file_name().and_then(|n| n.to_str()) == Some("AlicatStandardGases.json") { out.push(p); }
                    }
                }
            }
            let mut found = Vec::new();
            walk(base, &mut found);
            candidates.extend(found);
        }
    }
    candidates
}

fn vendored() -> Vec<GasEntry> {
    let parsed: Vendored = serde_json::from_str(VENDORED_JSON.trim_start_matches('\u{feff}')).unwrap_or(Vendored { gases: Vec::new() });
    parsed.gases.into_iter().filter(|g| !g.short.is_empty()).collect()
}

fn load() -> Loaded {
    let mut guard = CACHE.lock().unwrap();
    if let Some(existing) = guard.as_ref() {
        return Loaded { rows: existing.rows.clone(), source: existing.source.clone() };
    }
    for path in flowvision_files() {
        let rows = parse_flowvision(&path);
        if !rows.is_empty() {
            let loaded = Loaded { rows, source: format!("FlowVision 气体表（{}）", path.display()) };
            *guard = Some(Loaded { rows: loaded.rows.clone(), source: loaded.source.clone() });
            return loaded;
        }
    }
    let loaded = Loaded { rows: vendored(), source: "内置气体表（取自 FlowVision 2，随程序分发）".into() };
    *guard = Some(Loaded { rows: loaded.rows.clone(), source: loaded.source.clone() });
    loaded
}

pub fn gas_entries() -> Vec<GasEntry> { load().rows }

pub fn gas_names() -> Vec<String> { gas_entries().into_iter().map(|g| g.short).collect() }

pub fn gas_id(name: &str) -> Option<i64> {
    let target = name.trim().to_lowercase();
    gas_entries().into_iter().find(|g| g.short.to_lowercase() == target).and_then(|g| g.id)
}

pub fn gas_catalogue_source() -> String { load().source }
