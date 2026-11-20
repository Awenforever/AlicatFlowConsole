
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')

# 1. device remembers which register holds its gas
p = ROOT / 'alicat_console' / 'models.py'
t = p.read_text(encoding='utf-8')
old = '''    setpoint_mode: str = "text"
    setpoint_counts: float = 64000.0'''
assert old in t, 'model anchor'
new = '''    setpoint_mode: str = "text"
    setpoint_counts: float = 64000.0
    # Register holding the gas id: 46 on the GP07 units, 125 on the newer
    # firmware (both recovered from FlowVision's own register traffic).
    gas_register: int = 0'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')

# 2. bus: write the gas and verify by the device's own frame
p = ROOT / 'alicat_console' / 'bus.py'
t = p.read_text(encoding='utf-8')
old2 = '''    def shut_device(self, device: DeviceConfig) -> Frame:'''
assert old2 in t, 'bus anchor'
new2 = '''    def set_gas(self, device: DeviceConfig, gas_name: str) -> Frame:
        """Change the calibrated gas and prove it took by reading the frame."""
        self._check_write()
        from .gases import gas_id

        gas = (gas_name or "").strip()
        identifier = gas_id(gas)
        if identifier is None:
            raise TransportError(f"{gas!r} 不在气体表里，无法写入")
        register = int(device.gas_register or 0)
        if register <= 0:
            raise TransportError(
                f"{device.label}: 未配置气体寄存器，拒绝写入")
        transport = self._transport(device)
        command = f"{device.unit_id}$$W{register}={identifier}"
        transport.transact(command, retries=0)
        # The data frame carries the gas the meter now uses: that is the proof.
        frame = self.poll_device(device)
        if frame.gas and frame.gas.strip().upper() != gas.upper():
            raise TransportError(
                f"{device.label}: 写入 {gas}({identifier}) 后回读为 "
                f"{frame.gas!r}，气体未生效")
        return frame

    def shut_device(self, device: DeviceConfig) -> Frame:'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('gas write path added')
