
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


# ---- new tokens -----------------------------------------------------------
sub('alicat_console/ui/card_metrics.py',
    '''    grid_setpoint_h: int = 16''',
    '''    grid_setpoint_h: int = 16
    # the editable setpoint: the inner line edit had its own fixed height, so
    # the digits were clipped at the bottom once the card grew
    setpoint_input_h: int = 22
    # the unit pill beside the setpoint (both views) and the drag grip
    unit_btn_font: float = 9.5
    unit_btn_h: int = 15
    drag_handle: int = 18''')

sub('alicat_console/ui/card_metrics.py',
    '''        "telemetry_font", "sign_font",
    )''',
    '''        "telemetry_font", "sign_font", "unit_btn_font",
    )''')

sub('alicat_console/ui/card_metrics.py',
    '''    WEIGHT_TOKENS = ("action_btn", "action_icon", "role_mark_w",
                     "role_mark_h", "badge_height")''',
    '''    WEIGHT_TOKENS = ("action_btn", "action_icon", "role_mark_w",
                     "role_mark_h", "badge_height", "setpoint_input_h",
                     "unit_btn_h", "drag_handle", "meta_icon")''')

# ---- meta icons become real attributes so they can grow --------------------
sub('alicat_console/ui/main_window.py',
    '''        temp_icon = QLabel()
        temp_icon.setPixmap(icon("thermometer", "#EF4444", 10).pixmap(10, 10))
        temp_icon.setFixedSize(11, 11)''',
    '''        temp_icon = QLabel()
        temp_icon.setPixmap(icon("thermometer", "#98A2B3", 10).pixmap(10, 10))
        temp_icon.setFixedSize(11, 11)
        self.temp_icon = temp_icon''')

sub('alicat_console/ui/main_window.py',
    '''        press_icon = QLabel()
        press_icon.setPixmap(icon("pressure", "#7C3AED", 10).pixmap(10, 10))
        press_icon.setFixedSize(11, 11)''',
    '''        press_icon = QLabel()
        press_icon.setPixmap(icon("pressure", "#98A2B3", 10).pixmap(10, 10))
        press_icon.setFixedSize(11, 11)
        self.press_icon = press_icon''')

sub('alicat_console/ui/main_window.py',
    '''        wind_icon = QLabel()
        wind_icon.setPixmap(icon("wind", "#3B82F6", 10).pixmap(10, 10))
        wind_icon.setFixedSize(11, 11)''',
    '''        wind_icon = QLabel()
        wind_icon.setPixmap(icon("wind", "#98A2B3", 10).pixmap(10, 10))
        wind_icon.setFixedSize(11, 11)
        self.wind_icon = wind_icon''')
print('tokens and meta attributes added')
