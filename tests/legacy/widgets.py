"""Legacy widget implementations retained only as frozen test evidence."""
from PySide6.QtCore import *  # noqa
from PySide6.QtGui import *  # noqa
from PySide6.QtWidgets import *  # noqa
from alicat_console.ui.main_window import *  # noqa: F401,F403


class FlowBar(QWidget):
    """Full-scale flow bar with a setpoint cursor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.actual: float | None = None
        self.setpoint: float | None = None
        self.full_scale = 0.0
        self.tolerance_pct = 2.0
        self.device_color = "#2F6FED"
        self.color = "#98A2B3"
        self.af = 0.0
        self.sf = 0.0
        self.status = "无数据"
        self.perfect = False
        self.alarm = False
        self._phase = 0
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)
        self.setFixedHeight(10)
        self.setMinimumWidth(80)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def _tick(self) -> None:
        self._phase = (self._phase + 0.16) % (math.pi * 2)
        self.update()

    def _sync_timer(self) -> None:
        if self.perfect:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()

    def set_values(self, actual: float | None, setpoint: float | None,
                   full_scale: float, tolerance_pct: float,
                   device_color_hex: str) -> None:
        self.actual = actual
        self.setpoint = setpoint
        self.full_scale = full_scale
        self.tolerance_pct = tolerance_pct
        self.device_color = device_color_hex
        self.color, self.af, self.sf, self.status, self.perfect, self.alarm = (
            _flow_visual(actual, setpoint, full_scale, tolerance_pct, device_color_hex)
        )
        self.setToolTip(f"读数 {_fmt(actual)} · 设定 {_fmt(setpoint)}")
        self._sync_timer()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        h = self.height()
        track = QRectF(0, (h - 4) / 2, self.width(), 4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(185, 198, 216, 71))
        painter.drawRoundedRect(track, 2, 2)
        if self.af > 0:
            painter.setBrush(QColor(self.color))
            painter.drawRoundedRect(
                QRectF(0, (h - 4) / 2, self.width() * self.af, 4), 2, 2
            )
        if self.setpoint is not None and self.full_scale > 0:
            x = self.width() * self.sf
            painter.setPen(QPen(QColor("#475467"), 1))
            painter.drawLine(int(x), 1, int(x), h - 1)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#344054"))
            painter.drawPolygon(QPolygonF([
                QPointF(x, 0), QPointF(x + 3, 3),
                QPointF(x, 6), QPointF(x - 3, 3),
            ]))
            if self.perfect:
                painter.setBrush(QColor(self.device_color))
                for i in range(4):
                    angle = self._phase * 0.6 + i * 1.6
                    px = x + math.cos(angle) * 7
                    py = h / 2 + math.sin(angle) * 5
                    painter.drawEllipse(QPointF(px, py), 1.2, 1.2)
        painter.end()


class SetpointEditor(QWidget):
    """Editable setpoint with an explicit check affordance."""

    submitted = Signal(str)
    editing_changed = Signal(bool)
    cancelled = Signal()

    def __init__(self, unit: str, decimals: int = 4, compact: bool = False,
                 parent=None):
        super().__init__(parent)
        self.unit = unit
        self.decimals = max(0, min(8, int(decimals)))
        self._value: float | None = None
        self._compact = compact
        self._plain = False
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(3)
        self.caption = QLabel("设定")
        self.caption.setStyleSheet("font-size:9.5px; color:#667085;")
        self.input = SetpointInput(self)
        self.check = QToolButton(self)
        self.check.setText("")
        self.check.setObjectName("setpointCheck")
        self.check.setFixedSize(20, 20)
        self.check.setIcon(self._check_icon())
        self.check.setIconSize(QSize(12, 12))
        self.check.setCursor(Qt.PointingHandCursor)
        self.check.setFocusPolicy(Qt.NoFocus)
        self.check.setToolTip("确认（Enter）")
        self.check.setStyleSheet(
            "QToolButton#setpointCheck {"
            " border:1px solid rgba(47,111,237,0.30); border-radius:6px;"
            " background:rgba(239,248,255,0.9); color:#175CD3;"
            " font-size:13px; font-weight:700; padding:0; }"
            "QToolButton#setpointCheck:hover { background:#DCEBFF; }"
            "QToolButton#setpointCheck:disabled {"
            " color:#98A2B3; border-color:rgba(152,162,179,0.25);"
            " background:rgba(248,250,252,0.55); }"
        )
        row.addWidget(self.caption)
        row.addWidget(self.input, 1)
        row.addWidget(self.check)
        self.input.returnPressed.connect(self._submit)
        self.check.clicked.connect(self._submit)
        self.input.focus_changed.connect(self.editing_changed)
        self.input.cancelled.connect(self._cancel)
        self.set_compact(compact)
        self.set_value(None)

    @staticmethod
    def _check_icon() -> QIcon:
        pix = QPixmap(14, 14)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#175CD3"), 2.0, Qt.SolidLine,
                            Qt.RoundCap, Qt.RoundJoin))
        painter.drawPolyline(QPolygonF([
            QPointF(2.5, 7.2), QPointF(5.7, 10.4), QPointF(11.8, 3.8)
        ]))
        painter.end()
        return QIcon(pix)

    def set_compact(self, compact: bool) -> None:
        self._compact = compact
        self.caption.setVisible(not compact)
        self.input.setFixedWidth(57 if compact else 78)
        self.setFixedHeight(24 if compact else 30)

    def set_plain(self, plain: bool) -> None:
        """Render the setpoint as typography, with an inline focus edit."""
        self.caption.setVisible(False)
        self.check.setVisible(False)
        self._plain = plain
        self.setFixedHeight(24)
        self.input.setFixedWidth(56)
        self.input.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setFixedWidth(68)
        if plain:
            self.input.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            # Read as typography, never as a form field: the caret is the
            # only cue that it can be edited.
            self.input.setCursor(Qt.IBeamCursor)
            self.input.setStyleSheet(
                "QLineEdit#setpointInput {"
                " font-size:13px; font-weight:600;"
                " color:#182235; background:transparent; border:none;"
                " padding:0; }"
                "QLineEdit#setpointInput:focus {"
                " background:transparent; border:none; padding:0;"
                " selection-background-color:#2F6FED; selection-color:#FFFFFF; }"
                "QLineEdit#setpointInput:disabled { color:#98A2B3;"
                " background:transparent; }"
            )

    def set_value(self, value: float | None, decimals: int | None = None) -> None:
        if decimals is not None:
            decimals = max(0, min(8, int(decimals)))
        if (value == self._value and decimals in (None, self.decimals)
                and not self.input.hasFocus()):
            return
        if decimals is not None:
            self.decimals = decimals
        self._value = value
        if not self.input.hasFocus():
            self.input.setText(
                "" if value is None else f"{value:.{self.decimals}f}"
            )
        if self._plain:
            width = max(48, self.input.fontMetrics().horizontalAdvance(
                self.input.text() or "0.000"
            ) + 4)
            self.input.setFixedWidth(width)
            self.setFixedWidth(width + 2)
        self.input.setToolTip(f"设定值（{self.unit}）· Enter 确认")

    def set_tone(self, tone: str) -> None:
        """Colour the setpoint with the card's state.

        The setpoint is part of the same statement as the reading: when the
        loop is in 告警 the target turns red too, instead of staying black
        beside a red reading.
        """
        ink = {"error": "#C0322F", "warn": "#B54708"}.get(tone)
        if ink is None:
            ink = "#98A2B3" if tone == "muted" else "#182235"
        if getattr(self, "_tone_ink", None) == ink:
            return
        self._tone_ink = ink
        base = (
            "QLineEdit#setpointInput {"
            f" font-size:{'13px' if self._plain else '15.5px'};"
            " font-weight:600;"
            " font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
            f" color:{ink}; background:transparent; border:none; padding:0; }}"
            "QLineEdit#setpointInput:focus {"
            " background:transparent; border:none; padding:0;"
            " selection-background-color:#2F6FED; selection-color:#FFFFFF; }"
            "QLineEdit#setpointInput:disabled { color:#98A2B3;"
            " background:transparent; }"
        )
        self.input.setStyleSheet(base)
        self.caption.setStyleSheet(
            f"font-size:9.5px; color:{ink}; font-weight:600;"
            if ink not in ("#182235", "#98A2B3")
            else "font-size:9.5px; color:#667085;"
        )

    def set_enabled(self, enabled: bool) -> None:
        self.input.setEnabled(enabled)
        self.check.setEnabled(enabled)
        if not enabled:
            self.input.setToolTip("连接后可手动设定")

    def _submit(self) -> None:
        text = self.input.text().strip()
        self.input.clearFocus()
        self.submitted.emit(text)

    def _cancel(self) -> None:
        self.input.setText(
            "" if self._value is None else f"{self._value:.{self.decimals}f}"
        )
        self.input.clearFocus()
        self.cancelled.emit()


class FlowGauge(QWidget):
    """Half-circle automotive-style flow gauge, full-scale referenced."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.actual: float | None = None
        self.setpoint: float | None = None
        self.full_scale = 0.0
        self.tolerance_pct = 2.0
        self.unit = ""
        self.device_color = "#2F6FED"
        self.color = "#98A2B3"
        self.af = self.sf = 0.0
        self.status = "无数据"
        self.perfect = False
        self.alarm = False
        self.alert_tone = ""
        self.window: tuple[float, float] = (0.0, 1.0)
        self.show_setpoint_text = True
        self._phase = 0
        # Particle bursts: one spawn event releases a small group, so the
        # stream reads as puffs rather than a queue of single grains.  The
        # age/life pair drives a short, deterministic trail.
        self._particles: list[dict] = []
        self._spawn_clock = 0.0
        self._spawn_serial = 0
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)
        self.setMinimumHeight(72)
        self.dial_offset = 0
        # Grid cards grow with the panel; the dial grows with them.
        self.scale = 1.0
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_scale(self, scale: float) -> None:
        scale = max(0.8, min(2.6, float(scale)))
        if abs(scale - self.scale) > 0.015:
            self.scale = scale
            self.update()

    def sizeHint(self) -> QSize:
        s = getattr(self, "scale", 1.0)
        return QSize(int(180 * s), int(92 * s))

    def set_alert_tone(self, tone: str) -> None:
        if tone != self.alert_tone:
            self.alert_tone = tone
            self.update()

    def _tick(self) -> None:
        self._phase = (self._phase + 0.16) % (math.pi * 2)
        self._advance_particles()
        self.update()

    def _advance_particles(self) -> None:
        """Release 1-3 grains at a time, then age the visible bunch."""
        if (not self.perfect or self.actual is None
                or abs(self.actual) < 1e-9):
            self._particles.clear()
            self._spawn_clock = 0.0
            return
        self._spawn_clock += 0.04
        if self._spawn_clock >= 0.28:
            self._spawn_clock = 0.0
            self._spawn_serial += 1
            burst = 1 + (self._spawn_serial * 5) % 3
            for spot in range(burst):
                seed = (self._spawn_serial * 17 + spot * 7) % 97
                # Each grain enters the arc at its own point instead of at the
                # dial's left end: a burst used to appear as one fat blob
                # because all of its grains were drawn on the same pixel.
                self._particles.append({
                    "age": 0.0,
                    "life": 3.85 + ((seed * 13) % 40) / 100.0,
                    "seed": seed,
                    "head": 0.02 + ((self._spawn_serial * 5 + spot * 3) % 9) * 0.045,
                    "band": ((self._spawn_serial * 2 + spot * 3) % 3) - 1,
                })
        for particle in self._particles:
            particle["age"] += 0.04
        self._particles = [
            particle for particle in self._particles
            if particle["age"] < particle["life"]
        ]

    def _sync_timer(self) -> None:
        if self.perfect:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            self._particles.clear()
            self._spawn_clock = 0.0

    ALARM_COLOR = "#C0322F"     # 告警: red
    WARN_COLOR = "#B54708"      # 异常: amber

    def tone_color(self) -> str:
        """State colour for the arc and the reading (never the empty slot)."""
        if self.alert_tone == "error":
            return self.ALARM_COLOR
        if self.alert_tone == "warn":
            return self.WARN_COLOR
        return self.color

    def _arc_brush(self) -> QBrush:
        """Same-family gradient: pale -> full colour on target -> darker past."""
        base = QColor(self.tone_color())
        pale = QColor(mix_with_white(base.name(), 0.55))
        dark = base.darker(158)
        grad = QLinearGradient(0, 0, max(1, self.width()), 0)
        grad.setColorAt(0.0, pale)
        grad.setColorAt(0.5, base)
        grad.setColorAt(1.0, dark)
        return QBrush(grad)

    @staticmethod
    def _arc_tone_at(base: QColor, across: float) -> QColor:
        """Colour of the progress arc at a horizontal position (0..1).

        Mirrors the gradient built in _arc_brush: pale at the left, the device
        colour in the middle, darker past the middle.
        """
        pale = QColor(mix_with_white(base.name(), 0.55))
        dark = QColor(base).darker(158)
        if across <= 0.5:
            other = pale
            t = across * 2.0
        else:
            other = dark
            t = (across - 0.5) * 2.0
        return QColor(
            round(base.red() + (other.red() - base.red()) * t),
            round(base.green() + (other.green() - base.green()) * t),
            round(base.blue() + (other.blue() - base.blue()) * t),
        )

    def _paint_particles(self, painter: QPainter, cx: float, cy: float,
                         radius: float, stroke: int) -> None:
        """Locked on target: irregular grains drift from the scale start and
        converge, linearly, onto the setpoint graduation.

        Each grain wanders a little on its own (a few sine terms at
        incommensurate rates read as Brownian drift) while its position along
        the arc advances at a constant rate toward the target tick.
        """
        if self.actual is None or abs(self.actual) < 1e-9:
            return                                  # nothing flowing, no show
        base = QColor(self.tone_color())
        # Converge on the arc's own end (the reading), not on the setpoint
        # graduation: the stream belongs to the filled arc.
        target = self.af
        t = self._phase
        for particle in self._particles:
            u = min(1.0, particle["age"] / particle["life"])
            seed = particle["seed"]
            # Larger exponent: the grains cover the first part of the arc at a
            # fair pace, then bleed off speed so the last stretch crawls into
            # the tick instead of arriving with a snap.  The head offset means
            # grains of one burst start at different points along the arc, so
            # they read as separate beads rather than one swelling dot.
            head = particle.get("head", 0.0)
            ease = 1.0 - (1.0 - u) ** 5.2
            travel = head + (1.0 - head) * ease
            ang = math.pi * (1.0 - target * travel)
            # The lane is clamped by the grain radius so no bead hangs over
            # the arc edge, which read as a stray dot floating outside it.
            size = stroke * (0.085 + 0.055 * (seed % 7) / 7.0)
            room = max(0.0, stroke / 2.0 - size - stroke * 0.07 - 0.5)
            band = particle.get("band", 0)
            r = radius + band * room
            px = math.cos(ang) * r
            py = -math.sin(ang) * r
            # Brownian wobble: two incommensurate sines per axis, calmer as
            # the grain nears the tick.  The seed keeps every grain in a
            # burst on its own path without making the trail a fixed queue.
            wob = stroke * 0.07 * (1.0 - u) ** 0.5
            jx = wob * (math.sin(t * 2.7 + seed * 0.61) * 0.7
                        + math.sin(t * 6.1 + seed * 0.22) * 0.3)
            jy = wob * (math.cos(t * 3.3 + seed * 0.43) * 0.7
                        + math.cos(t * 7.9 + seed * 0.17) * 0.3)
            # Hold the grains near-full strength for most of the run: the old
            # sine fade left them washed out exactly where they should read as
            # a stream, and the tail only dims as it lands on the arc end.
            fade = 0.55 + 0.45 * math.sin(math.pi * u) ** 0.45
            # The grain takes the colour of the arc it is sitting on: a light
            # tint where the arc is pale, the deep tone near the tick.  A
            # single pale colour everywhere made the pile at the tick look
            # white against the dark end of the arc.
            # Take the colour of the arc directly under the grain: the arc is
            # a left-to-right gradient (pale -> colour -> deep), so sampling it
            # by x is the only way to avoid a pale patch before the tick.
            # One deep tone for every grain.  Sampling the arc colour made the
            # beads on the pale half read as white specks, which is exactly
            # what looked unnatural; a deeper tone can never do that.
            grain = QColor(base).darker(122)
            grain.setAlpha(int(120 + 90 * fade) if seed % 3 else 235)
            painter.setPen(Qt.NoPen)
            painter.setBrush(grain)
            # (size is computed above, before the lane clamp)
            if seed % 3 == 0:
                core = QColor(base).darker(146)
                core.setAlpha(190)
                painter.setBrush(core)
                painter.drawEllipse(
                    QPointF(cx + px + jx, cy + py + jy), size * 0.72, size * 0.72)
                painter.setBrush(grain)
            painter.drawEllipse(QPointF(cx + px + jx, cy + py + jy), size, size)

    def set_values(self, actual: float | None, setpoint: float | None,
                   full_scale: float, tolerance_pct: float, unit: str,
                   device_color_hex: str,
                   window: tuple[float, float] | None = None) -> None:
        self.actual = actual
        self.setpoint = setpoint
        self.full_scale = full_scale
        self.tolerance_pct = tolerance_pct
        self.unit = unit
        self.device_color = device_color_hex
        # af/sf are display fractions owned by paintEvent (window-relative);
        # the full-scale fractions from _flow_visual must not overwrite them.
        self.color, _af, _sf, self.status, self.perfect, self.alarm = (
            _flow_visual(actual, setpoint, full_scale, tolerance_pct, device_color_hex)
        )
        if window:
            self.window = (float(window[0]), float(window[1]))
        # A stable tooltip: rewriting it every poll made the flat tooltip
        # vanish as soon as the pointer moved over a live card.
        self._sync_timer()
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        # The dial sits on the bottom edge of its box and the reading lives
        # inside the arc; anchoring at ~2/3 height left a dead band under the
        # number that made the tile look bottom-heavy.
        cx, cy = w / 2, h * 0.96
        radius = min(w * 0.46, h * 0.88)
        lo, hi = self.window or (0.0, self.full_scale)
        if hi - lo < 1e-9:
            lo, hi = 0.0, max(1e-9, self.full_scale)
        span = hi - lo

        def frac(value: float) -> float:
            return max(0.0, min(1.0, (value - lo) / span))

        target_af = frac(self.actual) if self.actual is not None else self.af
        target_sf = frac(self.setpoint) if self.setpoint is not None else self.sf
        self._target_af = target_af
        self._target_sf = target_sf
        # Ease the *drawn* fractions toward the window-relative targets.  The
        # setpoint is the middle graduation, so a converged gauge parks the
        # marker at 0.5 and grows the arc from the centre to the reading.
        moving = False
        for name, target in (("af", target_af), ("sf", target_sf)):
            current = getattr(self, name)
            if abs(target - current) > 0.0004:
                setattr(self, name, current + (target - current) * 0.22)
                moving = True
            else:
                setattr(self, name, target)
        if moving or (self.perfect and not self.alert_tone):
            if not self._timer.isActive():
                self._timer.start()
        elif self._timer.isActive():
            self._timer.stop()
        cy += getattr(self, "dial_offset", 0)
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        # One pixel thicker than before: the grains now ride lanes inside the
        # band, and they need the room to stay separate.
        # A large dial needs a heavier band or it reads as a hairline.
        stroke_boost = 1.0 + 0.32 * max(0.0, self.scale - 1.35)
        stroke = int(round((9 if w < 250 else 10) * self.scale * stroke_boost))

        # The empty slot never changes colour: only the progress arc and the
        # reading speak for the state, so the dial stays calm under an alarm.
        painter.setPen(QPen(QColor(185, 198, 216, 89), stroke,
                            Qt.SolidLine, Qt.RoundCap))
        painter.drawArc(rect, 180 * 16, -180 * 16)
        # Fill from the scale's left end to the reading with a same-family
        # gradient: pale at the low end, the full colour on target, darker
        # past it.  The setpoint sits at the middle graduation, so a settled
        # loop fills exactly half the dial.
        if self.af > 0.001:
            painter.setPen(QPen(self._arc_brush(), stroke,
                                Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(rect, 180 * 16, -int(self.af * 180 * 16))

        # A gas mismatch is not a "locked on target" moment: the particles
        # belong to a healthy loop only.
        if self.perfect and not self.alert_tone:
            self._paint_particles(painter, cx, cy, radius, stroke)
        if self.perfect and self.actual is not None and abs(self.actual) < 1e-9:
            self.actual_marker_hidden = True
        else:
            self.actual_marker_hidden = False

        if self.setpoint is not None and self.full_scale > 0:
            angle = math.radians(180 - 180 * self.sf)
            mark = self.scale
            p1 = (cx + (radius - 10 * mark) * math.cos(angle),
                  cy - (radius - 10 * mark) * math.sin(angle))
            p2 = (cx + (radius + 4 * mark) * math.cos(angle),
                  cy - (radius + 4 * mark) * math.sin(angle))
            # Slender needle, always neutral: the setpoint graduation is a
            # fixed reference and must not borrow the state colour.
            pen = QPen(QColor("#475467"), 0.9 * self.scale)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(QPointF(*p1), QPointF(*p2))
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#344054"))
            painter.drawEllipse(QPointF(*p2), 1.7 * self.scale,
                                1.7 * self.scale)
            # The halo is suppressed near the top of the arc, where it would
            # bloom over the readout caption.
            top_clear = p2[1] > cy - radius * 0.72
            if self.perfect and top_clear:
                # "Locked on target": two concentric ripples that expand and
                # fade from the marker, plus a steady inner glow.  Reads as a
                # confirmation ring rather than a random sparkle.
                cycle = (self._phase / (2 * math.pi)) % 1.0
                for offset, spread in ((0.0, 13.0), (0.5, 9.0)):
                    t = (cycle + offset) % 1.0
                    ring_r = 2.0 + spread * t
                    alpha = int(120 * (1.0 - t) ** 2)
                    if alpha <= 2:
                        continue
                    ring = QColor(self.device_color)
                    ring.setAlpha(alpha)
                    painter.setBrush(Qt.NoBrush)
                    painter.setPen(QPen(ring, 1.4))
                    painter.drawEllipse(QPointF(*p2), ring_r, ring_r)
                glow = QColor(self.device_color)
                glow.setAlpha(46)
                painter.setPen(Qt.NoPen)
                painter.setBrush(glow)
                painter.drawEllipse(QPointF(*p2), 4.4, 4.4)

        font = QFont(self.font())
        font.setPointSizeF((8.0 if w < 250 else 8.5) * self.scale)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor("#98A2B3"))
        font.setPointSizeF((21 if w < 250 else 23) * self.scale)
        font.setBold(True)
        painter.setFont(font)
        # A negative reading keeps a reserved minus slot at the left of the
        # number, so the digits stay put when the sign appears.  Digits and
        # sign are decided here together: letting the tone latch colour one
        # of them and not the other is what made the number look late.
        metrics = painter.fontMetrics()
        sign_w = metrics.horizontalAdvance("-") + 2
        negative = self.actual is not None and self.actual < 0
        painter.setPen(QColor("#C0322F" if negative else self.tone_color()))
        magnitude = abs(self.actual) if self.actual is not None else None
        actual_text = _fmt_flow(magnitude)
        # The number keeps the centre it always had; the sign moves left
        # into space beside it.  Centring sign+number together was what
        # pushed every reading to the right once the slot existed.
        digits_w = metrics.horizontalAdvance(actual_text)
        digits_left = (w - digits_w) / 2.0
        unit_top = h - int(round(19 * self.scale))
        # The reading sits in a box that grows with the dial: a fixed 30 px
        # box clipped the glyphs once the font passed ~22 px, which is why a
        # large tile showed bracket-like fragments instead of digits.
        digits_h = int(round(30 * self.scale))
        if negative:
            painter.drawText(QRectF(digits_left - sign_w,
                                    unit_top - digits_h, sign_w, digits_h),
                             Qt.AlignRight | Qt.AlignVCenter, "-")
        painter.drawText(QRectF(digits_left, unit_top - digits_h,
                                digits_w, digits_h),
                         Qt.AlignCenter, actual_text)

        font.setPointSizeF((9.5 if w < 250 else 10.5) * self.scale)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor("#667085"))
        painter.drawText(QRectF(0, unit_top, w, int(round(15 * self.scale))),
                         Qt.AlignCenter, self.unit)





        painter.end()


class SourceButton(QToolButton):
    """Click to pick a column; press-and-drag onto the table to bind it."""

    activated = Signal()
    drag_started = Signal()
    drag_moved = Signal(QPoint)
    drag_finished = Signal(QPoint)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._press = QPoint()
        self._dragging = False

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return
        self._press = event.globalPosition().toPoint()
        self._dragging = False
        self.setDown(True)
        self.grabMouse()
        event.accept()

    def mouseMoveEvent(self, event) -> None:
        if not self.isDown():
            super().mouseMoveEvent(event)
            return
        pos = event.globalPosition().toPoint()
        if not self._dragging:
            if (pos - self._press).manhattanLength() < 5:
                event.accept()
                return
            self._dragging = True
            self.drag_started.emit()
        self.drag_moved.emit(pos)
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if not self.isDown():
            super().mouseReleaseEvent(event)
            return
        self.setDown(False)
        self.releaseMouse()
        pos = event.globalPosition().toPoint()
        if self._dragging:
            self._dragging = False
            self.drag_finished.emit(pos)
        else:
            self.activated.emit()
        event.accept()


class UnitButton(QToolButton):
    """Read-only unit label: the instrument decides, we only show it."""

    unit_changed = Signal(str)

    def __init__(self, unit: str, parent=None):
        super().__init__(parent)
        self.setObjectName("unitButton")
        self.setText((unit or "sccm").lower())
        self.setCursor(Qt.ArrowCursor)
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setEnabled(False)
        self.setToolTip("设备单位（只读）：软件只按这个单位换算显示")
        self.setStyleSheet(
            "QToolButton#unitButton { border:none; background:transparent;"
            " font-size:11.2px; color:#667085; padding:0 1px; }"
        )


def _flow_visual(actual: float | None, setpoint: float | None,
                 full_scale: float, tolerance_pct: float,
                 device_color_hex: str) -> tuple[str, float, float, str, bool, bool]:
    """Return (colour, actual fraction, setpoint fraction, label, perfect, alarm).

    Perfect uses the device identity colour; the intermediate state uses a
    desaturated version of that same colour; red is reserved for alarm.
    """
    if actual is None or setpoint is None or full_scale <= 0:
        return "#98A2B3", 0.0, 0.0, "无数据", False, False
    af = max(0.0, min(1.0, actual / full_scale))
    sf = max(0.0, min(1.0, setpoint / full_scale))
    # A percentage of the setpoint alone is meaningless at small flows: 2 % of
    # 0.05 slpm is 1 count, tighter than the sensor noise, so the card would
    # never read 完美.  The band is therefore the larger of the relative
    # tolerance and 0.5 % of full scale, which is the resolution the meter
    # actually offers.
    error = abs(actual - setpoint)
    band = max(abs(setpoint) * tolerance_pct / 100.0, full_scale * 0.005)
    wide = max(abs(setpoint) * max(8.0, tolerance_pct * 2) / 100.0,
               full_scale * 0.02)
    if actual > full_scale:
        return "#C0322F", af, sf, "超出满量程", False, True
    if error <= band:
        return device_color_hex, af, sf, "完美", True, False
    if error <= wide:
        return dim_color(device_color_hex), af, sf, "有偏差", False, False
    return "#C0322F", af, sf, "告警", False, True


class MiniGauge(QWidget):
    """Full-scale manometer: thin 240° dial, teardrop needle, window sector."""

    START = -120.0   # dial degrees at 0 % FS (0 deg = straight up)
    SPAN = 240.0     # degrees travelled from 0 % to 100 % FS

    def __init__(self, parent=None):
        super().__init__(parent)
        self.full_scale = 1.0
        self.setpoint = None
        self.actual = None
        self.window = (0.0, 1.0)
        self.color = "#2F6FED"
        self.unit = ""
        self._angle = self.START   # degrees, 0 = up
        self._velocity = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self.setMinimumSize(44, 54)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    # -- geometry ---------------------------------------------------------
    def ratio_for(self, value) -> float:
        if not self.full_scale or value is None:
            return 0.0
        return max(0.0, min(1.0, value / self.full_scale))

    def angle_for(self, ratio) -> float:
        """Dial degrees for a 0..1 ratio: the single mapping used by every
        element (track, sector, ticks, setpoint mark and needle)."""
        ratio = max(0.0, min(1.0, ratio))
        return self.START + ratio * self.SPAN

    @staticmethod
    def qt_angle(degrees: float) -> float:
        """Convert dial degrees (0 = up, clockwise) to Qt's arc convention
        (0 = 3 o'clock, counter-clockwise positive)."""
        return 90.0 - degrees

    # -- animation --------------------------------------------------------
    def set_values(self, actual, setpoint, full_scale, unit, color,
                   window) -> None:
        self.actual = actual
        self.setpoint = setpoint
        self.full_scale = full_scale or 1.0
        self.unit = unit
        self.color = color
        self.window = window
        if not self._timer.isActive():
            self._timer.start()
        self.update()

    def _target_angle(self) -> float:
        return self.angle_for(self.ratio_for(self.actual))

    def _tick(self) -> None:
        target = self._target_angle()
        # Spring + damping: overshoot, settle, never teleport.
        self._velocity += (target - self._angle) * 0.075
        self._velocity *= 0.90
        self._velocity = max(-9.0, min(9.0, self._velocity))
        self._angle += self._velocity
        if abs(target - self._angle) < 0.05 and abs(self._velocity) < 0.05:
            self._angle = target
            self._velocity = 0.0
            self._timer.stop()
        self.update()

    # -- painting ---------------------------------------------------------
    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = float(self.width()), float(self.height())
        cx, cy = w / 2.0, h * 0.58
        radius = max(6.0, min(w * 0.46, h * 0.46))
        rect = QRectF(cx - radius, cy - radius, radius * 2.0, radius * 2.0)
        track_w = 2.0

        # 1. Flat thin dial track.
        p.setPen(QPen(QColor("#E7ECF4"), track_w, Qt.SolidLine, Qt.FlatCap))
        p.drawArc(rect, int(self.qt_angle(self.START) * 16),
                  -int(self.SPAN * 16))

        # 2. Magnifier window: sector from the pivot plus a heavier arc on the
        #    track.  Both use angle_for(), so they cannot drift apart.
        if self.full_scale > 0:
            lo, hi = self.window
            start = self.ratio_for(lo)
            end = self.ratio_for(hi)
            if end > start:
                tint = QColor(self.color)
                a0 = self.angle_for(start)
                sweep = (end - start) * self.SPAN
                sector = QPainterPath()
                sector.moveTo(cx, cy)
                sector.arcTo(rect, self.qt_angle(a0), -sweep)
                sector.closeSubpath()
                tint.setAlpha(46)
                p.setPen(Qt.NoPen)
                p.setBrush(tint)
                p.drawPath(sector)
                tint.setAlpha(210)
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(tint, track_w + 1.6, Qt.SolidLine, Qt.FlatCap))
                p.drawArc(rect, int(self.qt_angle(a0) * 16), -int(sweep * 16))

        # 3. Five ticks, ends and quarter points.
        p.setPen(QPen(QColor("#C3CCDA"), 1.0, Qt.SolidLine, Qt.FlatCap))
        for i in range(5):
            ang = math.radians(self.angle_for(i / 4.0))
            r1 = radius - 1.0
            r2 = radius - 5.5
            p.drawLine(
                QPointF(cx + r1 * math.sin(ang), cy - r1 * math.cos(ang)),
                QPointF(cx + r2 * math.sin(ang), cy - r2 * math.cos(ang)),
            )

        # 4. Setpoint mark: the magnifier's centre lands here.
        if self.setpoint is not None:
            ang = math.radians(self.angle_for(self.ratio_for(self.setpoint)))
            mark = QColor(self.color)
            mark.setAlpha(150)
            p.setPen(QPen(mark, 1.6, Qt.SolidLine, Qt.FlatCap))
            p.drawLine(
                QPointF(cx + (radius + 1.5) * math.sin(ang),
                        cy - (radius + 1.5) * math.cos(ang)),
                QPointF(cx + (radius - 7.0) * math.sin(ang),
                        cy - (radius - 7.0) * math.cos(ang)),
            )

        # 5. Teardrop needle: hair-thin tail, pointed tip, no end dots.
        ang = math.radians(self._angle)
        ux, uy = math.sin(ang), -math.cos(ang)
        vx, vy = math.cos(ang), math.sin(ang)
        length = radius - 5.0
        tip = QPointF(cx + ux * length, cy + uy * length)
        widest = 0.10 * length
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2B3648"))
        p.drawPolygon(QPolygonF([
            tip,
            QPointF(cx + ux * widest + vx * 1.9, cy + uy * widest + vy * 1.9),
            QPointF(cx - ux * 2.4 + vx * 0.45, cy - uy * 2.4 + vy * 0.45),
            QPointF(cx - ux * 2.4 - vx * 0.45, cy - uy * 2.4 - vy * 0.45),
            QPointF(cx + ux * widest - vx * 1.9, cy + uy * widest - vy * 1.9),
        ]))
        p.end()


class RoleEmoji(QWidget):
    """Small emoji-style role mark that also works without a colour emoji font."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._role = "unknown"
        self._color = "#667085"
        self.setFixedSize(23, 25)

    def set_color(self, color: str) -> None:
        if color and color != self._color:
            self._color = color
            self.update()

    def set_role(self, role: str) -> None:
        self._role = role if role in ("fuel", "diluent", "coflow") else "unknown"
        self.setVisible(bool(self._role))
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.width() / 15.0, self.height() / 16.0)
        p.setPen(Qt.NoPen)
        ink = QColor(getattr(self, "_color", "#667085") or "#667085")
        if self._role == "fuel":
            p.setBrush(ink)
            flame = QPainterPath()
            flame.moveTo(7.5, 2.0)
            flame.cubicTo(11.5, 5.3, 12.5, 8.0, 10.3, 11.5)
            flame.cubicTo(9.1, 13.3, 5.6, 14.0, 3.6, 11.2)
            flame.cubicTo(1.6, 8.4, 4.0, 6.0, 6.4, 3.8)
            flame.cubicTo(6.1, 6.2, 7.2, 7.8, 8.3, 8.7)
            flame.cubicTo(8.8, 6.4, 8.0, 4.2, 7.5, 2.0)
            p.drawPath(flame)
            p.setBrush(QColor(255, 255, 255, 130))
            p.drawEllipse(QPointF(7.4, 10.3), 1.5, 2.1)
        elif self._role == "unknown":
            p.setPen(QPen(ink, 1.1))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(7.5, 4.2), 2.1, 2.1)
            p.drawEllipse(QPointF(3.4, 12.0), 2.1, 2.1)
            p.drawEllipse(QPointF(11.6, 12.0), 2.1, 2.1)
            p.drawLine(QPointF(6.4, 6.0), QPointF(4.2, 10.1))
            p.drawLine(QPointF(8.6, 6.0), QPointF(10.8, 10.1))
            p.drawLine(QPointF(5.4, 12.0), QPointF(9.6, 12.0))
        elif self._role == "diluent":
            drop = QPainterPath()
            drop.moveTo(7.5, 2.0)
            drop.cubicTo(12.0, 7.0, 11.5, 13.2, 7.5, 13.2)
            drop.cubicTo(3.5, 13.2, 3.0, 7.0, 7.5, 2.0)
            p.setBrush(ink)
            p.drawPath(drop)
            p.setBrush(QColor(255, 255, 255, 150))
            p.drawEllipse(QPointF(6.2, 7.8), 1.2, 1.8)
        elif self._role == "coflow":
            p.setPen(QPen(ink, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            for y, x in ((5.0, 2.0), (8.0, 4.2), (11.0, 3.0)):
                path = QPainterPath()
                path.moveTo(x, y)
                path.cubicTo(x + 4, y - 2.5, x + 7, y + 2.5, 13.0, y)
                p.drawPath(path)
        p.end()


class CardBorder(QWidget):
    """Animated rounded ring painted over a card.

    Re-applying a stylesheet on hover/focus re-polishes the whole card and
    every child, which stutters on entry into the setpoint editor.  Painting
    a single rounded rect is cheap, so the ring can animate smoothly.
    """

    def __init__(self, parent, color: str):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self._color = QColor(color)
        self._progress = 0.0
        self._editing = False
        self._link = "offline"
        self._pulse = 1.0

    def set_link(self, mode: str) -> None:
        self._link = mode if mode in ("online", "offline", "connecting") else "offline"
        self.update()

    def pulse_value(self) -> float:
        return self._pulse

    def set_pulse(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self._pulse) > 0.004:
            self._pulse = value
            self.update()

    pulse = Property(float, pulse_value, set_pulse)

    def _paint_link_bar(self, p: QPainter) -> None:
        h = self.height()
        if h <= 18:
            return
        if self._link == "offline":
            bar = QColor("#CBD5E1")
            alpha = 255
        elif self._link == "connecting":
            bar = QColor(self._color)
            alpha = int(70 + 170 * self._pulse)
        else:
            bar = QColor(self._color)
            alpha = 255
        bar.setAlpha(alpha)
        bar_rect = QRectF(1.4, 9.0, 3.2, max(1.0, h - 18.0))
        p.setPen(Qt.NoPen)
        p.setBrush(bar)
        p.drawRoundedRect(bar_rect, 1.6, 1.6)

    def progress_value(self) -> float:
        return self._progress

    def set_progress(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self._progress) > 0.002:
            self._progress = value
            self.update()

    progress = Property(float, progress_value, set_progress)

    def set_editing(self, active: bool) -> None:
        self._editing = bool(active)
        self.update()

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self._paint_link_bar(p)
        alpha = self._progress
        if alpha > 0.004:
            # Editing is shown by weight, not by swapping the identity colour:
            # a blue ring on a green device read as "this card became someone
            # else's".
            color = QColor(self._color)
            color.setAlpha(int(235 * alpha))
            rect = QRectF(self.rect()).adjusted(1.1, 1.1, -1.1, -1.1)
            p.setPen(QPen(color, 1.6))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(rect, 9.6, 9.6)
        p.end()


class SetpointInput(QLineEdit):
    """A setpoint line edit that tells the main window when it owns focus."""

    focus_changed = Signal(bool)
    cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("setpointInput")
        self.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.setFixedHeight(22)
        self.setToolTip("输入后 Enter 确认")
        self.setStyleSheet(
            "QLineEdit#setpointInput {"
            " font-size:11px; font-family:'SF Mono','Cascadia Mono','Consolas',monospace;"
            " color:#101828; background:#FFFFFF;"
            " border:1px solid rgba(185,198,216,0.75); border-radius:6px;"
            " padding:2px 5px;"
            " selection-background-color:#2F6FED; selection-color:#FFFFFF; }"
            "QLineEdit#setpointInput:focus {"
            " border:2px solid #2F6FED; background:#FFFFFF;"
            " selection-background-color:#2F6FED; selection-color:#FFFFFF; }"
            "QLineEdit#setpointInput:disabled {"
            " color:#98A2B3; background:rgba(248,250,252,0.7); }"
        )
        pal = self.palette()
        pal.setColor(QPalette.Highlight, QColor("#2F6FED"))
        pal.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
        self.setPalette(pal)

    def focusInEvent(self, event) -> None:
        super().focusInEvent(event)
        self.focus_changed.emit(True)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        self.focus_changed.emit(False)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape:
            self.cancelled.emit()
            event.accept()
            return
        super().keyPressEvent(event)



def _fmt(value: float | None, digits: int = 3) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def _fmt_flow(value: float | None, unit: str = "") -> str:
    """Format a reading with as much precision as it actually has.

    One decimal was fine for 250 sccm but turned every sub-0.1 reading into
    "0.0"; the dial now shows three decimals when the number is small, two in
    the units range and one once it is tens or more.
    """
    if value is None:
        return "—"
    size = abs(value)
    digits = 3 if size < 1 else (2 if size < 10 else 1)
    return f"{value:.{digits}f}"


def _nameplate_detail(device) -> str:
    """Return the model/serial part of a device label, if it carries one.

    Demo labels look like "C2H4 · 21-1-02-0-500-500 · #470593"; the card
    header already shows the gas, so only the remainder is interesting.
    """
    label = (device.label or "").strip()
    gas = (device.gas or "").strip()
    if not label:
        return ""
    if gas and label.lower().startswith(gas.lower()):
        rest = label[len(gas):].lstrip(" ·")
        rest = rest.lstrip("-–—: ").strip(" ·")
        if rest:
            return rest
    # A label that is the instrument's own nameplate ("<model> · S/N 565229")
    # has no gas prefix.  The serial is the part that identifies the unit, so
    # it goes in the header and the full model stays in the tooltip.
    marker = label.upper().find("S/N")
    if marker >= 0:
        # "S/N 565229 · <model>": the header keeps only the serial, because the
        # card is narrow and the serial is what tells two units apart.
        serial = label[marker:].split("·")[0].strip()
        return serial or label
    return label
