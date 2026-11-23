from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'modbus_bus.py'
t = p.read_text(encoding='utf-8')
old = '''    def _read(self, device: DeviceConfig, address: int, count: int) -> list[int]:
        unit = self.slave_address(device)
        reply = self._transport(device).exchange(build_read(unit, address, count))
        return parse_read(reply, unit, count)'''
assert old in t, 'read block'
new = '''    def _read(self, device: DeviceConfig, address: int, count: int) -> list[int]:
        unit = self.slave_address(device)
        last: Exception | None = None
        for attempt in range(2):
            try:
                reply = self._transport(device).exchange(
                    build_read(unit, address, count))
                return parse_read(reply, unit, count)
            except ModbusError as exc:
                last = exc
                time.sleep(0.12)
        raise last if last is not None else ModbusError('read failed')'''
t = t.replace(old, new, 1)
old2 = '''    def _write(self, device: DeviceConfig, address: int, values: list[int]) -> None:
        unit = self.slave_address(device)
        reply = self._transport(device).exchange(
            build_write_multiple(unit, address, values))
        parse_write_multiple(reply, unit, address, len(values))'''
assert old2 in t, 'write block'
new2 = '''    def _write(self, device: DeviceConfig, address: int, values: list[int]) -> None:
        unit = self.slave_address(device)
        last: Exception | None = None
        for attempt in range(2):
            try:
                reply = self._transport(device).exchange(
                    build_write_multiple(unit, address, values))
                parse_write_multiple(reply, unit, address, len(values))
                return
            except ModbusError as exc:
                last = exc
                time.sleep(0.12)
        raise last if last is not None else ModbusError('write failed')'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('modbus retries added')
