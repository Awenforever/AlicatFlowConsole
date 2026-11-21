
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


# --- status strip: drop the redundant device segment, add the daemon glyph ---
sub('alicat_console/ui/components.py',
    '''        # The current-condition segment is the visual anchor of the footer.
        self.health_icon = self._icon_label("check_circle", "#12B76A", 15)''',
    '''        # Daemon state lives at the very left: one glyph, no words.  The
        # tooltip carries the detail, because the footer is already dense.
        self.daemon_icon = self._icon_label("dot", "#98A2B3", 13)
        self.daemon_icon.setToolTip("界面直接管理串口")
        row.addWidget(self.daemon_icon)
        self._daemon_state = "local"
        self._daemon_blink = False
        from PySide6.QtCore import QTimer as _QTimer

        self._daemon_timer = _QTimer(self)
        self._daemon_timer.setInterval(650)
        self._daemon_timer.timeout.connect(self._blink_daemon)

        # The current-condition segment is the visual anchor of the footer.
        self.health_icon = self._icon_label("check_circle", "#12B76A", 15)''')

sub('alicat_console/ui/components.py',
    '''        self.device_icon = self._icon_label("device", "#0E9384", 14)
        row.addWidget(self.device_icon)
        self.conn_pill = QLabel("●")
        self.conn_pill.setStyleSheet("color:#98A2B3; font-size:9px;")
        self.conn_pill.setVisible(False)
        self.device_label = QLabel("在线设备 0/0")
        self.device_label.setObjectName("statusText")
        row.addWidget(self.device_label)
        row.addStretch(1)''',
    '''        # The device count belongs to the device panel header, not here:
        # repeating it in the footer only widened the strip.
        row.addStretch(1)''')

sub('alicat_console/ui/components.py',
    '''        self.memory_sep = self._sep()
        row.addWidget(self.memory_sep)''',
    '''        # The memory chip lives outside this strip, so its separator may only
        # exist while that chip does; a dangling rule is what the operator saw.
        self.memory_sep = self._sep()
        self.memory_sep.setVisible(False)
        row.addWidget(self.memory_sep)''')

sub('alicat_console/ui/components.py',
    '''    def _sep(self) -> QFrame:''',
    '''    def set_daemon_state(self, state: str, tooltip: str) -> None:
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

    def _sep(self) -> QFrame:''')

# --- the window feeds the glyph instead of the removed footer label ---
sub('alicat_console/ui/main_window.py',
    '''        if hasattr(self, "status_strip"):
            self.status_strip.device_label.setText(
                f"在线设备 {online}/{total}" if self.connected and total else (
                    "在线设备 连接中" if self.worker else "在线设备 未连接"
                )
            )''',
    '''        if hasattr(self, "status_strip"):
            self.status_strip.set_daemon_state(*self._daemon_status(online, total, alert_count))''')

sub('alicat_console/ui/main_window.py',
    '''    def _text_source_columns(self) -> list[tuple[str, str]]:''',
    '''    def _daemon_status(self, online: int, total: int,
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

    def _text_source_columns(self) -> list[tuple[str, str]]:''')
print('status strip reworked')
