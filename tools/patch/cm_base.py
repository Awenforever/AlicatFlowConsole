
from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console\\alicat_console\\ui\\card_metrics.py')
t = p.read_text(encoding='utf-8')
old = '''    def scaled(self, s: float) -> "CardMetrics":'''
assert old in t
new = '''    @classmethod
    def base(cls) -> "CardMetrics":
        return cls()

    def scaled(self, s: float) -> "CardMetrics":'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('base() added')
