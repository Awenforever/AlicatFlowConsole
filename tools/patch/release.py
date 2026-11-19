
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

helper = '''
    def _scale_height(self, widget, design_h: float) -> None:
        """Fixed height that follows the zoom, released at the design size.

        The baseline sized these rows itself; pinning them at 1.0 moved the
        approved design by a pixel, so the pin is only applied above 1.0.
        """
        def apply(s):
            if abs(s - 1.0) < 0.001:
                widget.setMinimumHeight(0)
                widget.setMaximumHeight(16777215)
            else:
                widget.setFixedHeight(self._px(design_h, s))
        self._scaled(apply)
'''

anchor = '    @staticmethod\n    def _px(value: float, scale: float) -> int:'
assert anchor in t, 'px anchor'
t = t.replace(anchor, helper + '\n' + anchor, 1)

# three row containers
replacements = [
    ('''        self._scaled(lambda s: self._top_container.setFixedHeight(
            self._px(26, s)))''', '        self._scale_height(self._top_container, 26)'),
    ('''        self._scaled(lambda s: self._scale_frame.setFixedHeight(
            self._px(26, s)))''', '        self._scale_height(self._scale_frame, 26)'),
    ('''        self._scaled(lambda s: self._meta_frame.setFixedHeight(
            self._px(14, s)))''', '        self._scale_height(self._meta_frame, 14)'),
]
for old, new in replacements:
    assert old in t, old[:50]
    t = t.replace(old, new, 1)

# the gas button keeps the baseline measurement at 1.0
old = '''        s = getattr(self, "_ui_scale", 1.0)
        self.gas_button.setFixedWidth(int(round(self._gas_w_design * s)))
        self.gas_button.setFixedHeight(int(round(25 * s)))'''
assert old in t, 'gas size anchor'
new = '''        s = getattr(self, "_ui_scale", 1.0)
        if abs(s - 1.0) < 0.001:
            self.gas_button.setMinimumWidth(self._gas_w_design)
            self.gas_button.setMaximumWidth(16777215)
            self.gas_button.setMinimumHeight(0)
            self.gas_button.setMaximumHeight(16777215)
        else:
            self.gas_button.setFixedWidth(int(round(self._gas_w_design * s)))
            self.gas_button.setFixedHeight(int(round(25 * s)))'''
t = t.replace(old, new, 1)

p.write_text(t, encoding='utf-8')
print('rows and gas button released at the design size')
