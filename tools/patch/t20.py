from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

# T20: confirm the unit write with a toast that names the EEPROM cost
old = "\n".join([
    "            self._append_log(",
    "                \"INFO\",",
    "                f\"{label}: 设备单位已改为 {device.unit}（回读确认），配置已同步。\",",
    "            )",
])
new = old + "\n" + "\n".join([
    "            self.show_toast(",
    "                f\"{label}: 单位已写入设备并回读确认（{device.unit}）。"
    " 注意：每次改变单位都会写入 EEPROM，这是有磨损的操作。\",",
    "                \"ok\", 4200,",
    "            )",
])
assert old in t, "unit ack anchor"
t = t.replace(old, new, 1)

# T20: gas selection writes the expectation and says so, pending GPIO verification
start = t.index('    def change_device_gas(self, device_id: str, gas: str) -> None:')
end = t.index('    def eventFilter(self, obj, event) -> bool:', start)
block = "\n".join([
    "    def change_device_gas(self, device_id: str, gas: str) -> None:",
    "        device = next((d for d in self.cfg.devices if d.id == device_id), None)",
    "        if device is None or not gas or device.gas == gas:",
    "            return",
    "        device.gas = gas",
    "        self._persist_config()",
    "        self._rebuild_cards()",
    "        # Writing a gas is a configured change and costs an EEPROM cycle,",
    "        # exactly like a unit change.  The command itself is still",
    "        # unverified on the rig, so only the software expectation moves",
    "        # here and the operator is told plainly.",
    "        self._append_log(",
    "            \"INFO\",",
    "            f\"{device.label}: 软件期望气体改为 {gas}；设备侧写入尚未验证，未下发。\",",
    "        )",
    "        self.show_toast(",
    "            f\"{device.label}: 气体已记录为 {gas}（尚未写入设备，需真机验证）。\",",
    "            \"warn\", 3600,",
    "        )",
    "",
    "",
])
t = t[:start] + block + t[end:]
p.write_text(t, encoding='utf-8')
print('T20 toasts applied')