
# -*- coding: utf-8 -*-
from pathlib import Path
ROOT = Path(r"E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console")
p = ROOT / "alicat_console" / "engine.py"
t = p.read_text(encoding="utf-8")

old = '        """Re-zero one flow sensor (device command $T, prefixed by the unit id).'
new = '        """Re-zero one flow sensor (device command $$V; $$P is pressure).'
assert old in t
t = t.replace(old, new, 1)

old2 = '        before = (snap.mass_flow, snap.pressure, snap.temperature)\n        try:\n            answer = self.bus.tare_device(device)'
new2 = ('        before = (snap.mass_flow, snap.pressure, snap.temperature)\n'
        '        self._note_eeprom_write(device, "调零")\n'
        '        try:\n'
        '            answer = self.bus.tare_device(device)')
assert old2 in t
t = t.replace(old2, new2, 1)

old3 = '        try:\n            self.bus.set_gas(device, gas)\n        except Exception as exc:  # noqa: BLE001 - reported to the operator'
new3 = ('        try:\n'
        '            self._note_eeprom_write(device, "改气体")\n'
        '            self.bus.set_gas(device, gas)\n'
        '        except Exception as exc:  # noqa: BLE001 - reported to the operator')
assert old3 in t
t = t.replace(old3, new3, 1)

old4 = '        try:\n            self.bus.set_units(device, target)\n        except Exception as exc:'
new4 = ('        try:\n'
        '            self._note_eeprom_write(device, "改单位")\n'
        '            self.bus.set_units(device, target)\n'
        '        except Exception as exc:')
assert old4 in t
t = t.replace(old4, new4, 1)
p.write_text(t, encoding="utf-8")
print("eeprom budget wired")
