
from pathlib import Path
root = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console"

# main window: watch AC state and say so once per change
p = Path(root) / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")

anchor = "    def open_diagnostics(self) -> None:"
block = '''    # -- machine power -------------------------------------------------
    def _check_power(self) -> None:
        """Warn once when the laptop leaves mains power.

        A console that dies on a flat battery looks exactly like a rig fault,
        so the transition is worth one line and one toast - and only on the
        transition, never on a timer.
        """
        from ..power import describe, power_state

        state = power_state()
        ac = state.get("ac")
        if ac is None:
            return
        previous = getattr(self, "_power_ac", None)
        self._power_ac = ac
        if previous is None or previous == ac:
            return
        if ac:
            self._append_log("INFO", f"供电恢复：{describe(state)}。")
            self.show_toast("已接回交流电", "ok", 2500)
        else:
            self._append_log(
                "WARN",
                f"笔记本已切换到电池供电（{describe(state)}）；"
                "电池耗尽会直接中断实验，请尽快接回电源。",
            )
            self.show_toast("笔记本正在用电池！请接回电源", "warn", 6000)

    def open_diagnostics(self) -> None:'''
assert anchor in text, "anchor"
text = text.replace(anchor, block, 1)

# start the watcher alongside the other timers
old2 = """        self.worker.tare_finished.connect(self.on_tare_finished)"""
new2 = """        self.worker.tare_finished.connect(self.on_tare_finished)
        self._power_timer = QTimer(self)
        self._power_timer.setInterval(30000)
        self._power_timer.timeout.connect(self._check_power)
        self._power_timer.start()
        self._check_power()"""
assert old2 in text, "timer anchor"
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("power watcher started")
