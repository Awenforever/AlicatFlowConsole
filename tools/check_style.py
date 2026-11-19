from pathlib import Path
p = Path('alicat_console/ui/theme.py')
t = p.read_text(encoding='utf-8')
import sys
sys.path.insert(0, '.')
from alicat_console.ui.theme import GLASS_STYLE, TOOLTIP_QSS
print('glass length', len(GLASS_STYLE))
print('opens', GLASS_STYLE.count('{'), 'closes', GLASS_STYLE.count('}'))
print('has sectionPanel rule:', 'sectionPanel' in GLASS_STYLE)
print('starts with:', repr(GLASS_STYLE[:80]))
print('ends with:', repr(GLASS_STYLE[-80:]))