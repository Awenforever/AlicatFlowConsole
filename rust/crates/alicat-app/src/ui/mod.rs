pub mod card_ring;
pub mod dialogs;
pub mod flow_gauge;
pub mod fonts;
pub mod help_content;
pub mod import_dialog;
pub mod main_view;
pub mod mini_gauge;
pub mod scan_dialog;
pub mod state;
pub mod taskbar_icon;
pub mod theme;
pub mod trend;
pub mod widgets;

pub use dialogs::Dialog;
pub use main_view::{render_offscreen, render_offscreen_at_pointer, MainView};
pub use state::UiState;

#[cfg(test)]
mod snapshot_tests;
