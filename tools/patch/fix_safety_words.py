
from pathlib import Path
ROOT = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")

def rep(rel, old, new):
    p = ROOT / rel
    t = p.read_text(encoding="utf-8")
    if old not in t:
        raise SystemExit("MISS " + rel + " :: " + old[:50])
    p.write_text(t.replace(old, new, 1), encoding="utf-8")

# 1) crash policy: two options only
rep("alicat_console/ui/dialogs.py",
'''        self.crash_combo = FlatCombo()
        self.crash_combo.addItem("归零并关阀（安全）", "zero")
        self.crash_combo.addItem("只关阀，保持设定", "hold")
        self.crash_combo.addItem("保持运行（不动作，实验继续）", "keep")''',
'''        self.crash_combo = FlatCombo()
        self.crash_combo.addItem("保证实际流量归零（关阀并归零）", "zero")
        self.crash_combo.addItem("保持实际流量不变（不关阀、不设零）", "keep")''')

# 2) drop the "shut 时关阀" switch: zeroing always closes the valve too
rep("alicat_console/ui/dialogs.py",
'''        self.hard_shut = FlatCombo()
        self.hard_shut.addItem("是，同时关阀", "yes")
        self.hard_shut.addItem("否，只设零", "no")
        self.hard_shut.setCurrentIndex(0 if self.cfg.safety.hard_shut else 1)

''', "")

rep("alicat_console/ui/dialogs.py",
'''        field(3, 0, "Shut 时关阀", self.hard_shut)''',
'''        field(3, 0, "", QWidget())''')

rep("alicat_console/ui/dialogs.py",
'''        hint = QLabel(
            "“关断/关阀”只作用于设备内部阀门：设定值归零并下发 HC 关阀，"
            "串口保持连接、设备仍在线可读，不会断开设备或断电。"
            "回读容差选“自动”时按量程的 0.1% 计算；关阀后再次应用会自动解除保持。")''',
'''        hint = QLabel(
            "全部归零 = 设定值归零 + 关闭设备内部阀门（HC 保持）；串口保持连接，"
            "设备仍在线可读，不会断开设备或断电。再次应用任何设定会自动解除关阀。"
            "“斜坡时间”是设定值从当前值渐变到目标值所用的时间，0 表示立即跳变；"
            "回读容差选“自动”时按量程的 0.1% 计算。")''')

rep("alicat_console/ui/dialogs.py",
'''        field(2, 0, "斜坡时间", self.ramp)''',
'''        field(2, 0, "设定值渐变时间", self.ramp)''')

# 3) collect(): stop reading hard_shut; it is always on now
rep("alicat_console/ui/dialogs.py",
'''        new.safety.hard_shut = str(self.hard_shut.currentData()) == "yes"''',
'''        new.safety.hard_shut = True''')

# 4) config validation accepts the two policies
rep("alicat_console/config.py",
'''    if getattr(cfg, "crash_policy", "zero") not in ("zero", "hold", "keep"):''',
'''    if getattr(cfg, "crash_policy", "zero") not in ("zero", "keep"):''')

# 5) daemon: no "hold" branch any more
rep("alicat_console/daemon.py",
'''            if policy == "hold":
                try:
                    self.bus.hold_closed(device)
                except Exception as exc:
                    self._note(f"{device.unit_id}: hold failed: {exc}")
                continue
''', "")
print("safety wording simplified")
