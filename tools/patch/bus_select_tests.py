from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_modbus_bus.py'
t = p.read_text(encoding='utf-8')
t = t.replace('from alicat_console.models import AppConfig, DeviceConfig, PortConfig', 'from alicat_console.bus_select import make_bus, uses_modbus' + chr(10) + 'from alicat_console.models import AppConfig, DeviceConfig, PortConfig')
t = t.replace('''if __name__ == "__main__":''', '''class BusSelectionTests(unittest.TestCase):
    def _cfg(self, protocol: str) -> AppConfig:
        return AppConfig(profile_name="t",
                         ports=[PortConfig(id="p1", port="COM_TEST",
                                           protocol=protocol)],
                         devices=[DeviceConfig(id="d1", label="d", gas="CH4",
                                               port_id="p1", unit_id="A")])

    def test_all_modbus_ports_select_the_modbus_bus(self):
        cfg = self._cfg("modbus")
        self.assertTrue(uses_modbus(cfg))
        self.assertEqual(type(make_bus(cfg)).__name__, "ModbusBus")

    def test_ascii_ports_keep_the_ascii_bus(self):
        cfg = self._cfg("ascii")
        self.assertFalse(uses_modbus(cfg))
        self.assertEqual(type(make_bus(cfg)).__name__, "AlicatBus")


if __name__ == "__main__":''')
p.write_text(t, encoding='utf-8')
print('bus selection tests added')