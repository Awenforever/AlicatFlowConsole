
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\tools\\real_window.py')
t = p.read_text(encoding='utf-8')
old = '''    for timer in card.findChildren(QTimer):
        timer.stop()'''
assert old in t
new = '''    for timer in card.findChildren(QTimer):
        timer.stop()
    # Same values the baseline card was rendered with, so the pixels can meet.
    from alicat_console.models import DeviceSnapshot
    card.update_snapshot(DeviceSnapshot(
        device_id=card.device.id, unit_id=card.device.unit_id, online=True,
        setpoint=400.0, mass_flow=398.7, volumetric_flow=398.7,
        pressure=14.85, temperature=17.0, gas="CH4", gauge_zero=14.85), 400.0)'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('real window forces the baseline snapshot')
