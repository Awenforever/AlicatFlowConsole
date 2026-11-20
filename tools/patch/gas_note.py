
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\view_state.py')
t = p.read_text(encoding='utf-8')
old = '''    alarms: list[str] = []
    if mismatch:
        alarms.append(
            f"气体不一致：期望 {device.gas}（列声明/设备设置） / "
            f"设备回读 {snap.gas}"
        )'''
assert old in t, 'alarm anchor'
new = '''    alarms: list[str] = []
    # The expectation is a setpoint, not a measurement: "期望 N2 / 设备配置 Air"
    # simply means the gas has not been written yet (or was just written and the
    # next poll has not landed).  Treating that as an alarm would make a gas
    # change impossible, so it is a neutral note; the real gate is preflight,
    # which refuses to apply a condition while the device reports another gas.
    gas_note = ""
    if mismatch:
        gas_note = (f"设备气体 {snap.gas}，期望 {device.gas}"
                    "（可写入同步，未同步前不允许应用工况）")'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('gas mismatch demoted to a note')
