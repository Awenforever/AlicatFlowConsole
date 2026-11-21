
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def read(p):
    return (ROOT / p).read_text(encoding='utf-8')


def write(p, t):
    (ROOT / p).write_text(t, encoding='utf-8')


def sub(path, old, new):
    t = read(path)
    assert old in t, (path, old[:70])
    write(path, t.replace(old, new, 1))


# config: display scale mode and value
sub('alicat_console/models.py',
    '''    crash_policy: str = "zero"''',
    '''    crash_policy: str = "zero"
    # Whole-window zoom.  "auto" scales with the logical desktop width so a
    # 4K panel does not leave 12 px text on a 3840 px canvas; "manual" uses
    # ui_scale.  Applied at startup via QT_SCALE_FACTOR, so it needs a restart.
    ui_scale_mode: str = "auto"
    ui_scale: float = 1.0''')

sub('alicat_console/config.py',
    '''        crash_policy=str(data.get("crash_policy", "zero") or "zero"),''',
    '''        crash_policy=str(data.get("crash_policy", "zero") or "zero"),
        ui_scale_mode=str(data.get("ui_scale_mode", "auto") or "auto"),
        ui_scale=float(data.get("ui_scale", 1.0) or 1.0),''')

# display page: the two controls
sub('alicat_console/ui/dialogs.py',
    '''        field(0, 0, "实际/设定容差", self.gauge_tolerance)
        field(0, 2, "趋势时间窗口", self.trend_window)''',
    '''        self.scale_mode = FlatCombo()
        self.scale_mode.addItem("自动（按桌面宽度）", "auto")
        self.scale_mode.addItem("手动", "manual")
        idx_mode = self.scale_mode.findData(
            getattr(self.cfg, "ui_scale_mode", "auto"))
        self.scale_mode.setCurrentIndex(max(0, idx_mode))
        self.scale_value = QDoubleSpinBox()
        self.scale_value.setRange(0.9, 2.0)
        self.scale_value.setSingleStep(0.05)
        self.scale_value.setDecimals(2)
        self.scale_value.setSuffix(" x")
        self.scale_value.setValue(float(getattr(self.cfg, "ui_scale", 1.0)))
        self.scale_value.setEnabled(self.scale_mode.currentData() == "manual")
        self.scale_mode.currentIndexChanged.connect(
            lambda _i: self.scale_value.setEnabled(
                self.scale_mode.currentData() == "manual"))

        field(0, 0, "实际/设定容差", self.gauge_tolerance)
        field(0, 2, "趋势时间窗口", self.trend_window)
        field(1, 0, "界面缩放", self.scale_mode)
        field(1, 2, "缩放倍数", self.scale_value)''')

# persist on accept
sub('alicat_console/ui/dialogs.py',
    '''        new.crash_policy = str(self.crash_combo.currentData() or "zero")''',
    '''        new.crash_policy = str(self.crash_combo.currentData() or "zero")
        new.ui_scale_mode = str(self.scale_mode.currentData() or "auto")
        new.ui_scale = float(self.scale_value.value())''')
print('display scale setting wired')
