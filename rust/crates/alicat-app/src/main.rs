//! AlicatFlowConsole entry point (Rust rewrite, P0 skeleton).
//!
//! P1 wires the diagnostic CLI modes, P4 replaces the placeholder screen with
//! the real egui UI; the clap surface and the --daemon switch already exist
//! here so the executable layout is fixed early.

use clap::Parser;

/// Alicat Manifold Vision — multi-gas flow workbench.
#[derive(Debug, Parser)]
#[command(name = "AlicatFlowConsole", version = alicat_core::APP_VERSION, about)]
struct Args {
    /// Run with the built-in simulator instead of serial instruments.
    #[arg(long)]
    demo: bool,
    /// Run the I/O daemon in this process.
    #[arg(long)]
    daemon: bool,
    /// Do not preconfigure ports or devices.
    #[arg(long)]
    no_config: bool,
}

struct SkeletonApp {
    demo: bool,
}

impl eframe::App for SkeletonApp {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        egui::CentralPanel::default().show(ui, |ui| {
            ui.heading(alicat_core::APP_NAME);
            ui.label(format!(
                "Rust rewrite skeleton {} — UI parity work starts in P4{}",
                alicat_core::version_label(),
                if self.demo { " (demo)" } else { "" }
            ));
        });
    }
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args = Args::parse();
    if args.daemon {
        println!("alicatd skeleton {} (daemon loop lands in P3)", alicat_core::APP_VERSION);
        return Ok(());
    }
    if args.no_config {
        println!("no-config mode is wired in P1");
        return Ok(());
    }
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_title(alicat_core::APP_NAME)
            .with_inner_size([1120.0, 700.0]),
        ..Default::default()
    };
    eframe::run_native(
        "Alicat Manifold Vision",
        options,
        Box::new(move |_cc| Ok(Box::new(SkeletonApp { demo: args.demo }))),
    )?;
    Ok(())
}
