import re
from pathlib import Path
root = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')

# helper
anchor = '''    @staticmethod
    def _px(value: float, scale: float) -> int:
        return int(round(value * scale))'''
assert anchor in t, 'px helper'
helper = anchor + '''

    @staticmethod
    def _num(value: float) -> str:
        """Format a font size the way Qt accepts it: 17, not 17.0."""
        text = f"{value:.1f}"
        return text[:-2] if text.endswith(".0") else text'''
t = t.replace(anchor, helper, 1)

# rewrite every hook-generated font-size expression
pattern = re.compile(r"round\(([0-9.]+) \* s, 1\)")
count = len(pattern.findall(t))
t = pattern.sub(lambda m: f"self._num(round({m.group(1)} * s, 1))", t)
p.write_text(t, encoding='utf-8')
print('font sizes reformatted:', count)