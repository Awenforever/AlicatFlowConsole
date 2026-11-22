from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'alicat_console' / 'modbus.py'
t = p.read_text(encoding='utf-8')
old = 'WRITE_SINGLE = 0x06'
assert old in t
t = t.replace(old, old + '\nWRITE_MULTIPLE = 0x10', 1)
old2 = '''def check_crc(frame: bytes) -> None:'''
assert old2 in t
new2 = '''def build_write_multiple(unit: int, address: int, values: list[int]) -> bytes:
    """FC16: write consecutive holding registers."""
    if not 1 <= len(values) <= 123:
        raise ModbusError("寄存器数量超出范围：" + str(len(values)))
    data = b"".join(int(value).to_bytes(2, "big") for value in values)
    body = struct.pack(">BBHHB", unit & 0xFF, WRITE_MULTIPLE,
                       address & 0xFFFF, len(values), len(data)) + data
    return _append_crc(body)


def parse_write_multiple(frame: bytes, unit: int, address: int,
                         count: int) -> None:
    """FC16 replies carry the start address and the register count."""
    check_crc(frame)
    if len(frame) != 8:
        raise ModbusError("多寄存器写应答长度异常：" + frame.hex())
    if frame[0] != unit or frame[1] != WRITE_MULTIPLE:
        raise ModbusError("多寄存器写应答头不符：" + frame.hex())
    echoed_address = int.from_bytes(frame[2:4], "big")
    echoed_count = int.from_bytes(frame[4:6], "big")
    if echoed_address != address & 0xFFFF or echoed_count != count:
        raise ModbusError("多寄存器写应答不符：" + str(echoed_address) + "/" + str(echoed_count))


def check_crc(frame: bytes) -> None:'''
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('FC16 added')