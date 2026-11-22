from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_modbus_bus.py'
t = p.read_text(encoding='utf-8')
anchor = 'class BusSelectionTests(unittest.TestCase):'
assert anchor in t
new = '''class ModbusScanTests(unittest.TestCase):
    def test_scan_reports_only_answering_slaves(self):
        device = DeviceConfig(id="d1", label="CH4", gas="CH4",
                              port_id="p1", unit_id="A")
        cfg = AppConfig(profile_name="t",
                        ports=[PortConfig(id="p1", port="COM_TEST",
                                          protocol="modbus")],
                        devices=[device])
        transport = FakeTransport(1, slave_registers())
        bus = ModbusBus(cfg, transport_factory=lambda _port: transport)
        found = bus.scan()
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["unit_id"], "A")
        self.assertEqual(found[0]["port_id"], "p1")


class BusSelectionTests(unittest.TestCase):'''
t = t.replace(anchor, new, 1)
p.write_text(t, encoding='utf-8')
print('scan test added')
