from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_modbus_bus.py'
t = p.read_text(encoding='utf-8')
anchor = 'class BusSelectionTests(unittest.TestCase):'
assert anchor in t
new = '''class PortProtocolPersistenceTests(unittest.TestCase):
    def test_protocol_survives_a_round_trip(self):
        import tempfile
        from alicat_console.config import load_config, save_config

        cfg = AppConfig(profile_name="t",
                        ports=[PortConfig(id="p1", port="COM_TEST",
                                          protocol="modbus")],
                        devices=[])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cfg.json"
            save_config(cfg, path)
            loaded = load_config(path)
        self.assertEqual(loaded.ports[0].protocol, "modbus")


class BusSelectionTests(unittest.TestCase):'''
t = t.replace(anchor, new, 1)
p.write_text(t, encoding='utf-8')
print('protocol persistence test added')