
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

old = '''        if hasattr(self, "status_strip"):
            self.status_strip.device_label.setText(
                f"在线设备 {online}/{total}" if self.connected and total else (
                    "在线设备 连接中" if self.worker else "在线设备 未连接"
                )
            )'''
assert old in t, 'device label block'
new = '''        if hasattr(self, "status_strip"):
            self.status_strip.set_daemon_state(
                *self._daemon_status(online, total, alert_count))'''
t = t.replace(old, new, 1)

anchor = '    def _text_source_columns(self) -> list[tuple[str, str]]:'
assert anchor in t
method = '''    def _daemon_status(self, online: int, total: int,
                       alert_count: int) -> tuple[str, str]:
        """What the footer glyph says about alicatd, in four states."""
        if not getattr(self.cfg, "io_daemon", False):
            return "local", "未启用守护进程：串口由界面直接管理"
        engine = getattr(self.worker, "engine", None) if self.worker else None
        reachable = bool(engine is not None and hasattr(engine, "ping")
                         and engine.ping())
        if not reachable:
            return "down", "守护进程 alicatd 不可达：设备当前无人在控，请检查服务"
        if not self.connected:
            return "degraded", "守护进程在运行，但界面尚未接管"
        problems = max(0, total - online) + max(0, alert_count)
        if problems:
            detail = []
            if total > online:
                detail.append(f"{total - online} 台离线")
            if alert_count:
                detail.append(f"{alert_count} 个告警")
            return "degraded", "守护进程正常：" + "、".join(detail)
        return "healthy", f"守护进程 alicatd 正常：{online}/{total} 在线，无告警"

'''
t = t.replace(anchor, method + anchor, 1)
p.write_text(t, encoding='utf-8')
print('daemon status wired into the window')
