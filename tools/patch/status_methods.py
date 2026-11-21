
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'components.py'
t = p.read_text(encoding='utf-8')
anchor = '''    @staticmethod
    def _icon_label('''
assert anchor in t, 'icon anchor'
methods = '''    def set_daemon_state(self, state: str, tooltip: str) -> None:
        """One glyph for the daemon: green tick, amber pulse, red cross."""
        state = state if state in ("healthy", "degraded", "down",
                                   "local") else "local"
        if not tooltip:
            tooltip = {
                "healthy": "守护进程正常",
                "degraded": "守护进程正常，但有设备需要关注",
                "down": "守护进程不可达",
                "local": "界面直接管理串口",
            }[state]
        changed = state != self._daemon_state
        self._daemon_state = state
        self.daemon_icon.setToolTip(tooltip)
        if state == "degraded":
            if not self._daemon_timer.isActive():
                self._daemon_blink = False
                self._daemon_timer.start()
        else:
            self._daemon_timer.stop()
        if changed or state != "degraded":
            self._paint_daemon()

    def _blink_daemon(self) -> None:
        self._daemon_blink = not self._daemon_blink
        self._paint_daemon()

    def _paint_daemon(self) -> None:
        from .icons import icon as _icon

        state = self._daemon_state
        if state == "healthy":
            name, color, size = "check_circle", "#12B76A", 14
        elif state == "degraded":
            name = "dot"
            color = "#F79009" if self._daemon_blink else "#D92D20"
            size = 13
        elif state == "down":
            name, color, size = "error", "#D92D20", 14
        else:
            name, color, size = "dot", "#98A2B3", 12
        self.daemon_icon.setPixmap(_icon(name, color, size).pixmap(size, size))
        self.daemon_icon.setFixedSize(size, size)

'''
t = t.replace(anchor, methods + anchor, 1)
p.write_text(t, encoding='utf-8')
print('daemon glyph methods inserted')
