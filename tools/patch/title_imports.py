
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')


def sub(path, old, new):
    p = ROOT / path
    t = p.read_text(encoding='utf-8')
    assert old in t, f"{path}: {old[:60]}"
    p.write_text(t.replace(old, new, 1), encoding='utf-8')


sub('alicat_console/ui/main_window.py',
    'from ..config import load_config, logs_dir, save_config',
    'from ..config import APP_TITLE, load_config, logs_dir, save_config')
sub('alicat_console/ui/dialogs.py',
    'from ..config import config_as_json, save_config, validate_config',
    'from ..config import APP_TITLE, config_as_json, save_config, validate_config')
sub('alicat_console/ui/diagnostics_dialog.py',
    'from ..config import config_as_json',
    'from ..config import APP_TITLE, config_as_json')
sub('alicat_console/app.py',
    'from .config import ConfigError, app_data_dir, config_path, load_config, save_config',
    'from .config import (APP_TITLE, ConfigError, app_data_dir, config_path,\n                     load_config, save_config)')
print('imports added')
