from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tests' / 'test_round22.py'
t = p.read_text(encoding='utf-8')

# the stub host needs the toast hook, and the confirmation box is gone
old = "        snap = types.SimpleNamespace(unit_label=readback)"
new = ("        host.toasts = []\n"
       "        host.show_toast = lambda text, tone=\"ok\", hold_ms=0: host.toasts.append(text)\n"
       "        snap = types.SimpleNamespace(unit_label=readback)")
assert old in t
t = t.replace(old, new, 1)

start = t.index('    def test_a_declared_unit_is_written_to_the_instrument(self):')
end = t.index('    def test_an_already_matching_unit_needs_no_write(self):')
block = '''    def test_a_declared_unit_is_converted_not_written(self):
        from alicat_console.ui.main_window import MainWindow

        device = _device(gas="CH4", unit="SCCM")
        mapping = MappingConfig(device_id="dev", column="E", header="old")
        host = self._host(mapping, readback="SCCM")
        notes = MainWindow._declared_from_header(
            host, device, "C2H4 (SLPM)", column="E")
        # The column declares SLPM; the instrument stays in SCCM and the
        # conversion happens in software, as the operator asked.
        self.assertEqual(device.unit, "SCCM")
        self.assertEqual(host.requested, [])
        self.assertEqual(host._pending_units, {})
        self.assertAlmostEqual(mapping.scale, 1000.0, places=6)
        self.assertTrue(any("自动换算" in text for text in host.toasts))
        # The gas rule is unchanged: the column wins, and it says so.
        self.assertEqual(device.gas, "C2H4")
        self.assertTrue(any("覆写为 C2H4" in text for text in host.toasts))

'''
t = t[:start] + block + t[end:]

# the remaining two tests no longer patch a dialog
t = t.replace('        with self._confirm():\n            MainWindow._declared_from_header(',
              '        if True:\n            MainWindow._declared_from_header(')
t = t.replace('        with self._confirm():\n            MainWindow._declared_from_header(\n',
              '        if True:\n            MainWindow._declared_from_header(\n')
t = t.replace('        with self._confirm():\n            notes = MainWindow._declared_from_header(',
              '        if True:\n            notes = MainWindow._declared_from_header(')
p.write_text(t, encoding='utf-8')
print('tests updated for the new binding rules')