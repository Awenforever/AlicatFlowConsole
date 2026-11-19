from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')


def sub(old, new):
    global t
    assert old in t, old[:70]
    t = t.replace(old, new, 1)


# thresholds follow the card maximum, with a small hysteresis band
sub('''    LIST_AUTO_WIDTH = 610
    GRID_AUTO_WIDTH = 510''',
    '''    # The panel switches to the list exactly when two grid tiles would have
    # to grow past their maximum, and back when the list can no longer show
    # every field.  The 20 px band stops the two rules from flapping.
    LIST_AUTO_WIDTH = int(CardBoard.switch_width())
    GRID_AUTO_WIDTH = LIST_AUTO_WIDTH - 20''')

p.write_text(t, encoding='utf-8')
print('auto switch thresholds follow the card maximum')