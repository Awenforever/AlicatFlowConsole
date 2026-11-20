
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\real_window.py')
t = p.read_text(encoding='utf-8')

old = '''    # Same values the baseline card was rendered with, so the pixels can meet.
    from alicat_console.models import DeviceSnapshot
    card.update_snapshot(DeviceSnapshot(
        device_id=card.device.id, unit_id=card.device.unit_id, online=True,
        setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
        pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85), 400.0)'''
assert old in t, 'snapshot block'
new = '''    # Drain anything already queued, then inject the baseline values and grab
    # without letting another event through.
    for _ in range(6):
        app.processEvents()
    from alicat_console.models import DeviceSnapshot
    card.update_snapshot(DeviceSnapshot(
        device_id=card.device.id, unit_id=card.device.unit_id, online=True,
        setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
        pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85), 400.0)
    print("injected: gauge.window=", card.gauge.window,
          "setpoint=", card.gauge.setpoint)'''
t = t.replace(old, new, 1)

old2 = '''    card.update()
    for _ in range(3):
        app.processEvents()
    card.grab().save(str(ROOT / "runtime" / "real-card.png"))'''
assert old2 in t, 'grab block'
new2 = '''    card.update()
    card.grab().save(str(ROOT / "runtime" / "real-card.png"))'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('probe injects then grabs immediately')
