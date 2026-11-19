from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tests' / 'test_stylesheet_health.py'
t = p.read_text(encoding='utf-8')
t = t.replace('for selector in ("sectionPanel", "statusStrip", "mainToolbar"):',
              'for selector in ("sectionPanel", "statusStrip", "filterBar"):', 1)
p.write_text(t, encoding='utf-8')
print('selector list corrected')