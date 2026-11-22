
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


# 1. diagnostics export uses the mac dialog
sub('alicat_console/ui/diagnostics_dialog.py',
    '''        path, _ = QFileDialog.getSaveFileName(
            self, "导出诊断报告", default, "文本文件 (*.txt)")''',
    '''        from .file_dialog import get_save_file_name

        path = get_save_file_name(
            self, "导出诊断报告", default, "文本文件 (*.txt)")''')

# 2. explicit panel width ceiling in grid mode
sub('alicat_console/ui/main_window.py',
    '''    LIST_AUTO_WIDTH = 610''',
    '''    LIST_AUTO_WIDTH = 610
    # Grid cards stop at MAX_CELL_W each, so a wider panel would only add
    # whitespace: cap it and let the operator use the list view instead.
    PANEL_MAX_WIDTH = 1180''')

sub('alicat_console/ui/main_window.py',
    '''        self._schedule_panel_view_check()''',
    '''        self._clamp_panel_width()
        self._schedule_panel_view_check()''')

sub('alicat_console/ui/main_window.py',
    '''    def _schedule_panel_view_check(self) -> None:''',
    '''    def _clamp_panel_width(self) -> None:
        if self.cfg.ui_view_mode != "grid":
            return
        total = max(self.main_split.width(), self.width())
        sizes = self.main_split.sizes()
        if len(sizes) != 2 or sizes[1] <= self.PANEL_MAX_WIDTH:
            return
        clamped = self.PANEL_MAX_WIDTH
        self.main_split.setSizes([max(0, total - clamped), clamped])

    def _schedule_panel_view_check(self) -> None:''')
print('diagnostics dialog + panel cap')
