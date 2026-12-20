//! Device-register commands through the Engine + simulator (control-port tools).
use alicat_core::engine::Engine;
use alicat_core::model::{AppConfig, DeviceConfig};
use alicat_core::simulator::SimulatorBus;

fn config() -> AppConfig {
    let mut cfg = AppConfig::default();
    cfg.devices = vec![DeviceConfig { id: "ch4_main".into(), label: "CH4 主流量".into(), gas: "CH4".into(), port_id: "bus1".into(), unit_id: "A".into(), unit: "SCCM".into(), role: "fuel".into(), full_scale: 500.0, max_setpoint: 500.0, decimals: 2, enabled: true, ..DeviceConfig::default() }];
    cfg
}

fn engine() -> Engine {
    let cfg = config();
    let bus = SimulatorBus::new(&cfg.devices, 0.0, false, 0.0).expect("simulator");
    let mut e = Engine::new(cfg, Box::new(bus));
    assert!(e.connect().connected);
    e
}

#[test]
fn register_read_write_same_and_guarded_write_through_the_simulator() {
    let mut e = engine();
    // fresh simulated registers read as 0
    let line = e.read_register("ch4_main", 7).expect("register read");
    assert_eq!(line, "A $$R7=0");
    // reg_same writes the value it just read back (one EEPROM cycle, state cannot change)
    let same = e.write_register_same("ch4_main", 7).expect("same write");
    assert_eq!(same.register, 7);
    assert_eq!(same.value, "0");
    assert_eq!(same.command, "A $$W7=0");
    assert_eq!(same.before, "A $$R7=0");
    assert!(same.after.contains("$$W7=0"), "echo of the write: {}", same.after);
    // guarded write: a mismatch with the declared current value aborts before writing
    let err = e.write_register("ch4_main", 7, 55, 1).unwrap_err().to_string();
    assert_eq!(err, "寄存器 7 当前是 0，与声明的 1 不符，未写入");
    assert_eq!(e.read_register("ch4_main", 7).unwrap(), "A $$R7=0", "nothing was written");
    // guarded write with the right expectation lands and is readable afterwards
    let w = e.write_register("ch4_main", 7, 55, 0).expect("guarded write");
    assert_eq!((w.register, w.current, w.target), (7, 0, 55));
    assert_eq!(w.command, "A $$W7=55");
    assert!(w.reply.contains("$$W7=55"), "{}", w.reply);
    assert_eq!(w.after, "A $$R7=55");
    assert_eq!(e.read_register("ch4_main", 7).unwrap(), "A $$R7=55");
    // reg_same now echoes the new value
    let same2 = e.write_register_same("ch4_main", 7).expect("same write 2");
    assert_eq!(same2.value, "55");
    assert_eq!(same2.command, "A $$W7=55");
    // another register is independent
    assert_eq!(e.read_register("ch4_main", 8).unwrap(), "A $$R8=0");
}

#[test]
fn ls_table_and_error_paths() {
    let mut e = engine();
    // LS answer: setpoint, unit code and unit text as the device sees it
    let ls = e.read_units_line("ch4_main").expect("ls");
    assert!(ls.starts_with("A ") && ls.contains("SCCM"), "LS answer: {ls}");
    // MB-style table: lines joined with " | "
    let table = e.read_device_table("ch4_main").expect("table");
    assert!(table.contains("D00 NAME"), "{table}");
    assert!(table.contains("D07 Gas"), "{table}");
    assert!(table.contains(" | "), "lines are joined: {table}");
    // unknown device / not connected
    assert_eq!(e.read_register("nope", 1).unwrap_err().to_string(), "没有设备 nope");
    assert_eq!(e.read_units_line("nope").unwrap_err().to_string(), "没有设备 nope");
    assert_eq!(e.read_device_table("nope").unwrap_err().to_string(), "没有设备 nope");
    let cfg = config();
    let mut off = Engine::new(cfg.clone(), Box::new(SimulatorBus::new(&cfg.devices, 0.0, false, 0.0).expect("simulator")));
    assert_eq!(off.read_register("ch4_main", 1).unwrap_err().to_string(), "尚未连接设备");
    assert_eq!(off.read_units_line("ch4_main").unwrap_err().to_string(), "尚未连接设备");
    assert_eq!(off.read_device_table("ch4_main").unwrap_err().to_string(), "尚未连接设备");
    assert!(off.write_register_same("ch4_main", 1).is_err());
}

#[test]
fn read_only_engine_refuses_register_writes_but_still_reads() {
    let mut e = engine();
    e.write_register("ch4_main", 7, 20, 0).expect("seed register");
    e.set_read_only(true);
    let err = e.write_register_same("ch4_main", 7).unwrap_err().to_string();
    assert!(err.contains("只读安全模式"), "{err}");
    let err = e.write_register("ch4_main", 7, 30, 20).unwrap_err().to_string();
    assert!(err.contains("只读安全模式"), "{err}");
    assert_eq!(e.read_register("ch4_main", 7).unwrap(), "A $$R7=20", "reads are still allowed and nothing changed");
}
