
import re
from pathlib import Path

p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\main_window.py')
t = p.read_text(encoding='utf-8')

helper = '''    @staticmethod
    def _fs(design: float, s: float) -> str:
        """Font size for a stylesheet.

        At the design size the original literal is returned unchanged (9.5px
        stays 9.5px), because the frozen baseline was drawn with exactly those
        strings; above it the size must be an integer or Qt ignores it.
        """
        if abs(s - 1.0) < 0.001:
            return f"{design:g}"
        return str(max(1, int(round(design * s))))

'''
anchor = '    @staticmethod\n    def _px(value: float, scale: float) -> int:'
assert anchor in t, 'px anchor'
t = t.replace(anchor, helper + anchor, 1)

pattern = re.compile(r"max\(1, int\(round\(([0-9.]+) \* s\)\)\)")
count = len(pattern.findall(t))
t = pattern.sub(lambda m: f"self._fs({m.group(1)}, s)", t)

p.write_text(t, encoding='utf-8')
print('font sizes keep the baseline literal at 1.0:', count)
