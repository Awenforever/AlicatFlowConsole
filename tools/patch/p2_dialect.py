
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:60])
    write(path, t.replace(old, new, 1))


sub('alicat_console/bus.py',
    '    def read_info(self, device: DeviceConfig,',
    '''    def detect_setpoint_dialect(self, device: DeviceConfig) -> str:
        """Decide whether this unit takes a text setpoint or a raw count.

        VE is answered by the 10v23 family and rejected by the GP07 units
        (A/E, 2011).  The probe is read-only, so it is safe to run on connect
        instead of hard-coding a dialect per Unit ID.
        """
        from .protocol import build_firmware

        t = self._transport(device)
        try:
            reply = t.transact(build_firmware(device.unit_id), retries=0)
        except Exception:
            return "counts"
        text = (reply or "").strip()
        if text.startswith("?") or not text:
            return "counts"
        return "text" if any(ch.isdigit() for ch in text) else "counts"

    def read_info(self, device: DeviceConfig,''')

sub('alicat_console/engine.py',
    '        self._noise_counts: dict[str, int] = {}',
    '''        self._noise_counts: dict[str, int] = {}
        self._eeprom_writes: dict[str, int] = {}
        self.dialect_notes: dict[str, str] = {}''')

sub('alicat_console/engine.py',
    '    def _snap_from_frame(self, device: DeviceConfig, frame: Frame,',
    '''    EEPROM_BUDGET = 2

    def _note_eeprom_write(self, device: DeviceConfig, what: str) -> None:
        count = self._eeprom_writes.get(device.id, 0) + 1
        self._eeprom_writes[device.id] = count
        if count > self.EEPROM_BUDGET:
            raise RuntimeError(
                f"{device.unit_id}: 本次会话已写 EEPROM {count - 1} 次，"
                f"达到上限 {self.EEPROM_BUDGET}；{what} 被拒绝")
        self._log("WARN", f"{device.unit_id}: EEPROM 写入 {what}"
                           f"（{count}/{self.EEPROM_BUDGET}）")

    def _apply_auto_dialect(self, device: DeviceConfig) -> None:
        """Replace a hard-coded dialect with a measured one."""
        mode = (getattr(device, "setpoint_mode", "") or "auto").lower()
        if mode not in ("auto", ""):
            return
        try:
            detected = self.bus.detect_setpoint_dialect(device)
        except Exception as exc:
            self._log("WARN", f"{device.unit_id}: 方言探测失败：{exc}")
            return
        device.setpoint_mode = detected
        self.dialect_notes[device.id] = detected
        self._log("INFO", f"{device.unit_id}: 设定值方言自动识别为 "
                           f"{'明文' if detected == 'text' else '刻度'}")

    def _snap_from_frame(self, device: DeviceConfig, frame: Frame,''')
print('dialect probe and eeprom budget added')
