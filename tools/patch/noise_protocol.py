
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(path):
    return (ROOT / path).read_text(encoding='utf-8')


def write(path, text):
    (ROOT / path).write_text(text, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, f"{path}: {old[:60]!r}"
    write(path, t.replace(old, new, 1))


# ---------------------------------------------------------------- errors
sub('alicat_console/protocol.py',
    '''class DeviceRejectedError(ProtocolError):
    """The device answered '?' or otherwise rejected a command."""''',
    '''class DeviceRejectedError(ProtocolError):
    """The device answered '?' or otherwise rejected a command."""


class FrameNoiseError(ProtocolError):
    """A frame arrived damaged.

    The line is unusable, but that says nothing about the link: a flaky USB
    bridge flips a byte now and then and the next poll is usually clean.  The
    engine treats this as a retryable condition instead of a dropout, which is
    the difference between "one bad frame" and "the device disappeared".
    """''')

sub('alicat_console/protocol.py',
    '''_NUM_RE = re.compile(r"^[+-]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:[eE][+-]?\\d+)?$")''',
    '''_NUM_RE = re.compile(r"^[+-]?(?:\\d+(?:\\.\\d*)?|\\.\\d+)(?:[eE][+-]?\\d+)?$")
# Two numbers glued together by a lost space: "+101.33+025.00".
_GLUED_SIGN = re.compile(r"(?<=[0-9.])(?=[+-][0-9.])")
# A unit id glued to the first number: "A+101.33".
_UNIT_GLUED = re.compile(r"^([A-Za-z])(?=[+-]?[0-9])")''')

# ---------------------------------------------------------------- parser
t = read('alicat_console/protocol.py')
start = t.index('def parse_frame(')
end = t.index('def format_frame(')
parser = '''def _resync(raw: str, expected_unit: str | None) -> str:
    """Drop whatever came before the frame we asked for.

    A USB bridge may echo the command, or a second unit on the same RS-485
    bus may answer late.  When we know the unit id, the frame starts at the
    last place where that id appears as a whole token.
    """
    if not expected_unit:
        return raw
    exp = expected_unit.strip().upper()
    if not exp:
        return raw
    pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(exp)}(?![A-Za-z0-9])",
                         re.IGNORECASE)
    hits = [m.start() for m in pattern.finditer(raw)]
    return raw[hits[-1]:].strip() if hits else raw


def parse_frame(line: str, expected_unit: str | None = None,
                setpoint_index: int = 4) -> Frame:
    raw = (line or "").replace("\\x00", "").strip()
    if not raw:
        raise ProtocolError("空响应")
    # A cheap USB bridge can flip bytes inside a frame.  Anything outside
    # printable ASCII means the line was damaged on the way in.
    if any(not (0x20 <= ord(ch) <= 0x7E) for ch in raw):
        raise FrameNoiseError(f"响应含不可打印字节：{raw[:80]!r}")
    raw = _resync(raw, expected_unit)
    if raw == "?":
        raise DeviceRejectedError("设备返回 ?（命令被拒绝或设备不支持）")

    # Repair the two separator faults that actually happen in the field.
    raw = _GLUED_SIGN.sub(" ", raw)
    match = _UNIT_GLUED.match(raw)
    if match and len(raw) > 1:
        raw = raw[0] + " " + raw[1:]
    tokens = raw.replace("\\r", " ").replace("\\n", " ").split()
    if not tokens:
        raise ProtocolError("空响应")

    unit = tokens[0].strip().upper()
    if expected_unit and unit != expected_unit.strip().upper():
        raise UnitMismatchError(
            f"期望 Unit ID {expected_unit}，收到 {unit}；可能串口/地址配置错误"
        )

    numeric: list[float] = []
    idx = 1
    while idx < len(tokens):
        value = _to_float(tokens[idx])
        if value is None:
            break
        if value != value or value in (float("inf"), float("-inf")) \\
                or abs(value) > 1e7:
            raise FrameNoiseError(f"数值越界，疑似位翻转：{tokens[idx]!r}")
        numeric.append(value)
        idx += 1

    if not numeric:
        raise FrameNoiseError(f"响应中没有可用数值：{raw[:160]}")
    if len(numeric) < 4:
        raise FrameNoiseError(
            f"数值字段过少（{len(numeric)}），疑似帧被截断：{raw[:160]}")

    gas = tokens[idx] if idx < len(tokens) else ""
    if gas and not gas.replace("-", "").isalnum():
        raise FrameNoiseError(f"气体字段损坏：{gas!r}")
    idx += 1 if gas else 0
    status: list[str] = []
    warnings: list[str] = []
    for token in tokens[idx:]:
        upper = token.strip().upper()
        if upper in STATUS_CODES:
            status.append(upper)
        elif upper:
            warnings.append(f"未知状态码/字段：{token}")

    if len(numeric) < 5:
        warnings.append(
            "数据帧数字字段少于 5 个；可能不是控制器，或数据帧被自定义。"
        )
    if setpoint_index >= len(numeric):
        warnings.append(
            f"setpoint 索引 {setpoint_index} 超出数字字段数 {len(numeric)}；"
            "请在设备设置中检查数据帧格式。"
        )
    return Frame(
        unit_id=unit,
        numeric=numeric,
        gas=gas,
        status=status,
        raw=raw,
        setpoint_index=setpoint_index,
        warnings=warnings,
    )


'''
write('alicat_console/protocol.py', t[:start] + parser + t[end:])
print('protocol hardened')
