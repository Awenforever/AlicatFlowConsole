from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'modbus_bus.py'
t = p.read_text(encoding='utf-8')
old = '''    def set_units(self, device: DeviceConfig, unit: str) -> str:
        raise ModbusError("Modbus 下的改单位命令尚未实现（避免误写 EEPROM）")'''
assert old in t
new = '''    def set_units(self, device: DeviceConfig, unit: str) -> str:
        """Change one reading's engineering units (command 65300 + offset)."""
        name = (unit or "").strip().upper()
        offset = None
        code = None
        if name in FLOW_UNIT_CODES:
            offset = READING_OFFSET_MASS_FLOW
            code = FLOW_UNIT_CODES[name]
        elif name in PRESSURE_UNIT_CODES:
            offset = READING_OFFSET_PRESSURE
            code = PRESSURE_UNIT_CODES[name]
        if code is None:
            raise ModbusError("Modbus 下未知单位：" + repr(unit))
        self.command(device, 65300 + offset, code)
        return name'''
t = t.replace(old, new, 1)
old2 = 'CMD_HOLD_VALVE = 6'
assert old2 in t
new2 = '''CMD_HOLD_VALVE = 6

# Reading offsets for the Set Reading Engineering Units command (65300).
READING_OFFSET_PRESSURE = 2
READING_OFFSET_MASS_FLOW = 7

# Appendix B values; only units the console offers today.
FLOW_UNIT_CODES = {"SCCM": 12, "SLPM": 7, "NLPM": 37, "NCCM": 42,
                   "LPM": 7, "CCM": 12, "CMM": 14, "SCMH": 13,
                   "SLM": 7, "MLPM": 4}
PRESSURE_UNIT_CODES = {"PSIA": 10, "PSI": 10, "KPA": 4}'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('set_units implemented')
