//! Core logic for Alicat Manifold Vision (Rust rewrite).
//!
//! P1 scope: model/config/protocol/transport/bus/discovery/gases/units/physics/
//! portinfo; engine/daemon/excel/session land in P2-P3. See docs/RUST-REWRITE-PLAN.md.

pub mod bus;
pub mod bus_select;
pub mod config;
pub mod control_port;
pub mod daemon;
pub mod daemon_boot;
pub mod daemon_client;
pub mod demo_profile;
pub mod diagnostics;
pub mod discovery;
pub mod dwell;
pub mod engine;
pub mod error;
pub mod excel;
pub mod excel_write;
pub mod experiment_stats;
pub mod gases;
pub mod header_truth;
pub mod model;
pub mod physics;
pub mod portinfo;
pub mod linkcheck;
pub mod linkwatch;
pub mod memory;
pub mod modbus;
pub mod modbus_bus;
pub mod protocol;
pub mod registers;
pub mod scan_apply;
pub mod session;
pub mod sheet_columns;
pub mod simulator;
pub mod startup;
pub mod stream_probe;
pub mod stream_buffer;
pub mod supply;
pub mod transport;
pub mod units;
pub mod util;
pub mod view_state;

pub const APP_NAME: &str = "Alicat Manifold Vision";
pub const APP_VERSION: &str = env!("CARGO_PKG_VERSION");

/// Product version shown in the UI and installers (single source, same as
/// the Python package's __version__ while the Rust rewrite reaches parity).
pub fn version_label() -> String { format!("v{}", APP_VERSION) }

pub use bus::{AlicatBus, FlowBus};
pub use engine::Engine;
pub use simulator::SimulatorBus;
pub use config::{default_config, load_config, save_config};
pub use error::{CoreError, CoreResult};
pub use model::{AppConfig, DeviceConfig, Frame, PortConfig};

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn version_matches_the_python_release_baseline() {
        assert_eq!(APP_VERSION, "0.4.0");
        assert_eq!(version_label(), "v0.4.0");
    }
}
