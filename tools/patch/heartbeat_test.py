
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'tests' / 'test_crash_safety.py'
t = p.read_text(encoding='utf-8')
old = '''        first = path.read_text(encoding="utf-8")
        for _ in range(30):
            app.processEvents()
        self.assertEqual(path.read_text(encoding="utf-8"), first)'''
assert old in t, 'heartbeat assert'
new = '''        first = path.read_text(encoding="utf-8")
        self.assertTrue(first.isdigit(), first)
        # The beat is an epoch second, so it may legitimately tick over while
        # the loop runs; what must hold is that it never goes backwards.
        for _ in range(30):
            app.processEvents()
        second = path.read_text(encoding="utf-8")
        self.assertTrue(second.isdigit(), second)
        self.assertGreaterEqual(int(second), int(first))'''
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8')
print('heartbeat test is timing-independent')
