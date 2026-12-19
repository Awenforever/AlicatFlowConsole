//! Core logic for Alicat Manifold Vision (Rust rewrite).
//!
//! P0 skeleton: the real modules (model/config/protocol/transport/bus/engine/
//! daemon/excel/session/simulator) land in P1-P3; see docs/RUST-REWRITE-PLAN.md.

pub const APP_NAME: &str = "Alicat Manifold Vision";
pub const APP_VERSION: &str = env!("CARGO_PKG_VERSION");

/// Product version shown in the UI and installers (single source, same as
/// the Python package's __version__ while the Rust rewrite reaches parity).
pub fn version_label() -> String {
    format!("v{}", APP_VERSION)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn version_matches_the_python_release_baseline() {
        assert_eq!(APP_VERSION, "0.4.0");
        assert_eq!(version_label(), "v0.4.0");
    }
}
