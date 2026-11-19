from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new, count=1):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, count)


# ---- 0. attribute + methods ----
sub("        self.is_grid = self.view_mode == \"grid\"",
    """        self.is_grid = self.view_mode == "grid"
        self._ui_scale = 1.0
        self._scale_hooks: list = []""")

sub("    def set_grid_height(self, height: int) -> None:",
    '''    def _scaled(self, apply) -> None:
        """Register a metric that must follow the card zoom.

        The standard view is the design at 1.0; every hook is an identity at
        that scale, so the baseline the operator approved cannot move.
        """
        self._scale_hooks.append(apply)
        apply(getattr(self, "_ui_scale", 1.0))

    @staticmethod
    def _px(value: float, scale: float) -> int:
        return int(round(value * scale))

    def set_grid_height(self, height: int) -> None:''')

# ---- 1. grid root margins ----
sub("""        root = QVBoxLayout(self)
        root.setContentsMargins(9, 6, 9, 5)
        root.setSpacing(0)
        self._build_top(root)""",
    """        root = QVBoxLayout(self)
        self._scaled(lambda s: root.setContentsMargins(
            self._px(9, s), self._px(6, s), self._px(9, s), self._px(5, s)))
        root.setSpacing(0)
        self._build_top(root)""")

# ---- 2. top row ----
sub("""        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(6)""",
    """        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        self._scaled(lambda s: top.setSpacing(self._px(6, s)))""")
sub("""        brand = QHBoxLayout()
        brand.setContentsMargins(0, 0, 0, 0)
        brand.setSpacing(2)""",
    """        brand = QHBoxLayout()
        brand.setContentsMargins(0, 0, 0, 0)
        self._scaled(lambda s: brand.setSpacing(self._px(2, s)))""")
sub("""            top.addSpacing(4)
            top.addWidget(self.identity, 0)""",
    """            self._identity_gap = QWidget(self)
            self._identity_gap.setFixedWidth(4)
            self._scaled(lambda s: self._identity_gap.setFixedWidth(
                self._px(4, s)))
            top.addWidget(self._identity_gap, 0)
            top.addWidget(self.identity, 0)""")
sub("""        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(2)""",
    """        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        self._scaled(lambda s: actions.setSpacing(self._px(2, s)))""")
sub('        self.identity.setStyleSheet("font-size:11px; color:#98A2B3;")',
    """        self._scaled(lambda s: self.identity.setStyleSheet(
            f"font-size:{round(11 * s, 1)}px; color:#98A2B3;"))""")

# ---- 3. reading row, gauge row ----
sub("""        scale_row = QHBoxLayout()
        scale_row.setContentsMargins(0, 0, 0, 0)
        scale_row.setSpacing(6)""",
    """        scale_row = QHBoxLayout()
        scale_row.setContentsMargins(0, 0, 0, 0)
        self._scaled(lambda s: scale_row.setSpacing(self._px(6, s)))""")
sub("""        gauge_row = QHBoxLayout()
        gauge_row.setContentsMargins(0, 0, 0, 0)
        gauge_row.setSpacing(4)""",
    """        gauge_row = QHBoxLayout()
        gauge_row.setContentsMargins(0, 0, 0, 0)
        self._scaled(lambda s: gauge_row.setSpacing(self._px(4, s)))""")

# ---- 4. meta row ----
sub("""        meta_row.setContentsMargins(0, 0, 0, 0)
        # Same rule as the list row: tight inside an item, 6 px between items.
        meta_row.setSpacing(3)""",
    """        meta_row.setContentsMargins(0, 0, 0, 0)
        # Same rule as the list row: tight inside an item, 6 px between items.
        self._scaled(lambda s: meta_row.setSpacing(self._px(3, s)))""")
sub("""        meta_row.addSpacing(6)
        grid_press = QHBoxLayout()""",
    """        self._meta_gap_a = QWidget(self)
        self._meta_gap_a.setFixedWidth(6)
        self._scaled(lambda s: self._meta_gap_a.setFixedWidth(self._px(6, s)))
        meta_row.addWidget(self._meta_gap_a)
        grid_press = QHBoxLayout()""")
sub("""        meta_row.addSpacing(6)
        meta_row.addWidget(wind_icon)""",
    """        self._meta_gap_b = QWidget(self)
        self._meta_gap_b.setFixedWidth(6)
        self._scaled(lambda s: self._meta_gap_b.setFixedWidth(self._px(6, s)))
        meta_row.addWidget(self._meta_gap_b)
        meta_row.addWidget(wind_icon)""")

# ---- 5. run hooks inside set_ui_scale ----
sub("""        self._ui_scale = scale
        s = scale""",
    """        self._ui_scale = scale
        s = scale
        for hook in list(self._scale_hooks):
            hook(scale)""")

p.write_text(t, encoding='utf-8')
print('scale hooks installed')