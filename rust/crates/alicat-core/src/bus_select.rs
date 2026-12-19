//! Pick the bus implementation for a configuration (port of alicat_console/bus_select.py).

use crate::bus::{AlicatBus, BusLogger, FlowBus};
use crate::model::AppConfig;
use crate::modbus_bus::ModbusBus;
use std::collections::BTreeSet;

/// True when every port that has an enabled device speaks Modbus.
pub fn uses_modbus(cfg: &AppConfig) -> bool {
    let ports: BTreeSet<&str> = cfg.devices.iter().filter(|d| d.enabled).map(|d| d.port_id.as_str()).collect();
    let selected: Vec<&crate::model::PortConfig> = cfg.ports.iter().filter(|p| ports.contains(p.id.as_str())).collect();
    if selected.is_empty() { return false; }
    selected.iter().all(|p| p.protocol.eq_ignore_ascii_case("modbus"))
}

/// ModbusBus when all enabled device ports speak Modbus, otherwise the ASCII AlicatBus.
pub fn make_bus(cfg: AppConfig, read_only: bool, raw_logger: Option<BusLogger>) -> Box<dyn FlowBus> {
    if uses_modbus(&cfg) { Box::new(ModbusBus::new(cfg, read_only)) } else { Box::new(AlicatBus::new(cfg, raw_logger, read_only)) }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::model::{DeviceConfig, PortConfig};

    fn port(id: &str, protocol: &str) -> PortConfig { PortConfig { id: id.into(), port: "COM9".into(), protocol: protocol.into(), baud: 19200, ..PortConfig::default() } }
    fn dev(id: &str, port_id: &str, enabled: bool) -> DeviceConfig { DeviceConfig { id: id.into(), label: id.into(), port_id: port_id.into(), unit_id: "A".into(), enabled, ..DeviceConfig::default() } }

    #[test]
    fn uses_modbus_requires_all_enabled_device_ports_to_be_modbus() {
        let mut cfg = AppConfig { ports: vec![port("bus1", "modbus"), port("bus2", "ascii")], devices: vec![dev("d1", "bus1", true)], ..AppConfig::default() };
        assert!(uses_modbus(&cfg));
        // case-insensitive protocol name
        cfg.ports[0].protocol = "MODBUS".into();
        assert!(uses_modbus(&cfg));
        // an enabled device on an ascii port makes the whole configuration ascii
        cfg.devices.push(dev("d2", "bus2", true));
        assert!(!uses_modbus(&cfg));
        // a disabled ascii device is ignored
        cfg.devices[1].enabled = false;
        assert!(uses_modbus(&cfg));
        // no enabled devices (or no matching ports) -> ascii
        cfg.devices.clear();
        assert!(!uses_modbus(&cfg));
        let no_ports = AppConfig { ports: vec![port("bus1", "modbus")], devices: vec![dev("d1", "missing", true)], ..AppConfig::default() };
        assert!(!uses_modbus(&no_ports));
    }

    #[test]
    fn make_bus_selects_modbus_bus_or_alicat_bus() {
        let modbus_cfg = AppConfig { ports: vec![port("bus1", "modbus")], devices: vec![dev("d1", "bus1", true)], ..AppConfig::default() };
        let mut bus = make_bus(modbus_cfg, true, None);
        assert!(bus.as_any_mut().downcast_mut::<ModbusBus>().is_some(), "expected ModbusBus");
        assert!(bus.as_any_mut().downcast_mut::<ModbusBus>().map(|b| b.read_only).unwrap_or(false));
        let ascii_cfg = AppConfig { ports: vec![port("bus1", "ascii")], devices: vec![dev("d1", "bus1", true)], ..AppConfig::default() };
        let mut bus = make_bus(ascii_cfg, false, None);
        assert!(bus.as_any_mut().downcast_mut::<AlicatBus>().is_some(), "expected AlicatBus");
    }
}
