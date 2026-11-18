
import sys, json
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.config import AppConfig, config_as_json, save_config, validate_config
from alicat_console.models import (AppConfig as AC, DeviceConfig, ExcelConfig,
                                   PortConfig, SafetyConfig)

cfg = AC(profile_name="rig-100.97.69.64")
cfg.ports = [
    PortConfig(id="bus_ch4", port="COM12", baud=19200, timeout_ms=450, retries=2,
               description="Prolific PL2303 · CH4 MFC"),
    PortConfig(id="bus_meters", port="COM13", baud=19200, timeout_ms=450, retries=2,
               description="Prolific PL2303 · He + Air meters"),
]
cfg.devices = [
    DeviceConfig(
        id="SN565229", label="S/N 565229 · MC-L-500", gas="CH4",
        port_id="bus_ch4", unit_id="B", unit="SCCM", role="fuel",
        full_scale=500.0, max_setpoint=500.0, decimals=2,
        gas_check=True, strict_control_check=False, enabled=True,
        setpoint_index=4,
        notes="铭牌 MC-L-500-S-CJ-V5-R5-MD8-SPV06-SA GAS:Ch4 WP:145 DP:14.5；"
              "COM12/Unit B/19200；SCCM 7/2（2 位小数）；带总流量字段",
    ),
    DeviceConfig(
        id="SN66740", label="S/N 66740 · MC-2SLPM-D", gas="He",
        port_id="bus_meters", unit_id="A", unit="SLPM", role="diluent",
        full_scale=2.0, max_setpoint=2.0, decimals=3,
        gas_check=True, strict_control_check=False, enabled=True,
        setpoint_index=4,
        notes="COM13/Unit A/19200；Mass 0–2.000 SLPM（3 位小数）；回读气体 He",
    ),
    DeviceConfig(
        id="SN61953", label="S/N 61953 · MCR-250SLPM", gas="Air",
        port_id="bus_meters", unit_id="E", unit="SLPM", role="coflow",
        full_scale=250.0, max_setpoint=250.0, decimals=1,
        gas_check=True, strict_control_check=False, enabled=True,
        setpoint_index=4,
        notes="COM13/Unit E/19200；Mass 0–250.0 SLPM（1 位小数）；回读气体 Air",
    ),
]
cfg.safety = SafetyConfig(on_failure="shut_all", poll_interval_ms=200,
                          verify_tolerance=0.0, ramp_seconds=0.0,
                          shut_on_exit="prompt", max_retries=2,
                          require_all_online=True, hard_shut=False)
cfg.excel = ExcelConfig(path="", layout="blocked", sheets=[], header_token="序号",
                        header_row=1, data_start_row=2, data_end_row=None,
                        pressure_column="B", mixture_column="C",
                        sequence_column="A", condition_id_column="", mappings=[])

errors, warnings = validate_config(cfg)
print("validate errors:", errors)
print("validate warnings:", warnings)
out = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\config.rig.json"
save_config(cfg, out)
print("written:", out)
print(open(out, encoding="utf-8").read()[:1200])
