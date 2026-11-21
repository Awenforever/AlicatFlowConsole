
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def sub(path, old, new):
    p = ROOT / path
    t = p.read_text(encoding='utf-8')
    assert old in t, f"{path}: {old[:60]}"
    p.write_text(t.replace(old, new, 1), encoding='utf-8')


# one display name, while the on-disk identity stays AlicatFlowConsole
sub('alicat_console/config.py',
    'APP_NAME = "AlicatFlowConsole"',
    'APP_NAME = "AlicatFlowConsole"\n# What the operator sees.  Paths keep using APP_NAME so升级不会搬走数据目录。\nAPP_TITLE = "Alicat Manifold Vision"')

sub('alicat_console/ui/main_window.py',
    '        self.setWindowTitle(f"  Alicat 多气体工况控制台 · v{__version__}")',
    '        self.setWindowTitle(f"  {APP_TITLE} · v{__version__}")')
sub('alicat_console/ui/main_window.py',
    '        bar = TitleBar(f"Alicat 多气体工况控制台", f"v{__version__}", self)',
    '        bar = TitleBar(APP_TITLE, f"v{__version__}", self)')
sub('alicat_console/ui/main_window.py',
    '        self.app_title = QLabel("Alicat 多气体工况控制台")',
    '        self.app_title = QLabel(APP_TITLE)')

sub('alicat_console/ui/dialogs.py',
    '        name = QLabel("Alicat 多气体工况控制台")',
    '        name = QLabel(APP_TITLE)')

sub('alicat_console/ui/diagnostics_dialog.py',
    'f"诊断报告  Alicat 多气体工况控制台 {__version__}"',
    'f"诊断报告  {APP_TITLE} {__version__}"')

# the display name for the OS/taskbar, without touching paths
sub('alicat_console/app.py',
    '    app.setApplicationName("AlicatFlowConsole")',
    '    app.setApplicationName("AlicatFlowConsole")\n    app.setApplicationDisplayName(APP_TITLE)')
print('display name switched to Alicat Manifold Vision')
