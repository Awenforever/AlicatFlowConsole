
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# worker: asynchronous gas change, mirroring units
p = ROOT / 'alicat_console' / 'worker.py'
t = p.read_text(encoding='utf-8')
old = '''    def change_units(self, device_id: str, unit: str) -> None:'''
assert old in t, 'worker anchor'
new = '''    def change_gas(self, device_id: str, gas: str) -> None:
        self._submit(9, "gas", (device_id, gas))

    def change_units(self, device_id: str, unit: str) -> None:'''
t = t.replace(old, new, 1)

old2 = '''    units_finished = Signal(str, bool, str)'''
if old2 in t:
    t = t.replace(old2, old2 + '''
    gas_finished = Signal(str, bool, str)''', 1)
else:
    # fall back to adding next to the class signals block
    old3 = '''    scan_finished = Signal(object)'''
    assert old3 in t, 'signals anchor'
    t = t.replace(old3, '''    scan_finished = Signal(object)
    gas_finished = Signal(str, bool, str)''', 1)

old4 = '''                elif action == "units":'''
assert old4 in t, 'dispatch anchor'
new4 = '''                elif action == "gas":
                    self._do_gas(payload)
                elif action == "units":'''
t = t.replace(old4, new4, 1)

old5 = '''    def _do_units(self, payload) -> None:'''
assert old5 in t, 'do_units anchor'
new5 = '''    def _do_gas(self, payload) -> None:
        device_id, gas = payload
        assert self.engine is not None
        ok, message = self.engine.change_gas(device_id, gas)
        self.gas_finished.emit(device_id, ok, message)
        self.snapshots_changed.emit(self.engine.snapshot_list())

    def _do_units(self, payload) -> None:'''
t = t.replace(old5, new5, 1)
p.write_text(t, encoding='utf-8')
print('worker gas path added')
