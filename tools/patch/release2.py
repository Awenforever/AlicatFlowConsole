
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:60]
    t = t.replace(old, new, 1)


sub('''        self._scaled(lambda s: self._scale_frame.setFixedHeight(
            self._px(26, s)))''',
    '        self._scale_height(self._scale_frame, 26)')
sub('''        self._scaled(lambda s: self._meta_frame.setFixedHeight(
            self._px(14, s)))''',
    '        self._scale_height(self._meta_frame, 14)')

sub('''    @staticmethod
    def _px(value: float, scale: float) -> int:''',
    '''    def _scale_height(self, widget, design_h: float) -> None:
        """Fixed height that follows the zoom, released at the design size.

        The baseline let these rows size themselves; pinning them at 1.0 moved
        the approved design by a pixel, so the pin only applies above 1.0.
        """
        def apply(s):
            if abs(s - 1.0) < 0.001:
                widget.setMinimumHeight(0)
                widget.setMaximumHeight(16777215)
            else:
                widget.setFixedHeight(self._px(design_h, s))
        self._scaled(apply)

    @staticmethod
    def _px(value: float, scale: float) -> int:''')

sub('''            self._scale_frame.setFixedHeight(int(round(26 * s)))''',
    '''            if abs(s - 1.0) < 0.001:
                self._scale_frame.setMinimumHeight(0)
                self._scale_frame.setMaximumHeight(16777215)
            else:
                self._scale_frame.setFixedHeight(int(round(26 * s)))''')

sub('''        s = getattr(self, "_ui_scale", 1.0)
        self.gas_button.setFixedWidth(int(round(self._gas_w_design * s)))
        self.gas_button.setFixedHeight(int(round(25 * s)))''',
    '''        s = getattr(self, "_ui_scale", 1.0)
        if abs(s - 1.0) < 0.001:
            # exactly the baseline: a minimum width and nothing else
            self.gas_button.setMinimumWidth(self._gas_w_design)
            self.gas_button.setMaximumWidth(16777215)
            self.gas_button.setMinimumHeight(0)
            self.gas_button.setMaximumHeight(16777215)
        else:
            self.gas_button.setFixedWidth(int(round(self._gas_w_design * s)))
            self.gas_button.setFixedHeight(int(round(25 * s)))''')

p.write_text(t, encoding='utf-8')
print('design-size release applied')
