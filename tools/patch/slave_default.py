from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
b = ROOT / 'alicat_console' / 'modbus_bus.py'
s = b.read_text(encoding='utf-8')
old = '''        explicit = int(getattr(device, "slave_address", 0) or 0)
        if explicit:
            return explicit
        unit = str(device.unit_id or "").strip().upper()
        if len(unit) == 1 and unit.isalpha():
            return ord(unit) - ord("A") + 1
        if unit.isdigit():
            return int(unit)
        raise ModbusError("无法把 Unit " + repr(device.unit_id) + " 映射为从站地址")'''
assert old in s, 'slave block'
new = '''        explicit = int(getattr(device, "slave_address", 0) or 0)
        if explicit:
            return explicit
        # Alicat's Modbus RTU default is slave 1 for every unit; the ASCII
        # unit letter (A/B/E...) does not select the Modbus address.  The
        # bench probe on 2026-11-23 found the CH4 unit (ASCII B) answering at 1.
        return 1'''
s = s.replace(old, new, 1)
b.write_text(s, encoding='utf-8')

t = ROOT / 'tests' / 'test_modbus_bus.py'
x = t.read_text(encoding='utf-8')
old2 = '''    def test_slave_address_maps_the_unit_letter(self):
        self.assertEqual(ModbusBus.slave_address(self.device), 1)
        self.device.unit_id = "E"
        self.assertEqual(ModbusBus.slave_address(self.device), 5)'''
assert old2 in x, 'test block'
new2 = '''    def test_default_slave_is_one_regardless_of_the_ascii_letter(self):
        self.assertEqual(ModbusBus.slave_address(self.device), 1)
        self.device.unit_id = "B"
        self.assertEqual(ModbusBus.slave_address(self.device), 1)
        self.device.unit_id = "E"
        self.assertEqual(ModbusBus.slave_address(self.device), 1)'''
x = x.replace(old2, new2, 1)
t.write_text(x, encoding='utf-8')

d = ROOT / 'docs' / 'Modbus-寄存器速查.md'
doc = d.read_text(encoding='utf-8')
doc += '\n## 台架实测（2026-11-23）\n\n- COM12 / 固件 10v23：从站地址 **1**（ASCII Unit B），说明 Modbus 从站地址与 Unit 字母无关，默认 1。\n- 优化读数块 types = [2,3,4,5,37,9]：压力、温度、体积流量、质量流量、质量流量设定值、累计——与实现映射一致。\n- 读数：14.77 PSIA、19.65 °C、流量 0、设定 0。\n'
d.write_text(doc, encoding='utf-8')
print('slave default fixed and docs updated')
