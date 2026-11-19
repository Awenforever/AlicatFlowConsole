from pathlib import Path
p = Path(r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\tests\test_diagnostics.py')
t = p.read_text(encoding='utf-8')
old = '''    def test_reset_forgets_every_episode(self):
        clock = self._clock([0.0, 1.0, 9.0])
        dog = LinkWatchdog(threshold_s=3.0, clock=clock)
        dog.observe([_Snap("d", "B", True)])
        dog.reset()
        dog.observe([_Snap("d", "B", False)])
        self.assertEqual([e for e in dog.observe([_Snap("d", "B", False)])], [])'''
new = '''    def test_reset_forgets_every_episode(self):
        clock = self._clock([0.0, 1.0, 9.0])
        dog = LinkWatchdog(threshold_s=3.0, clock=clock)
        dog.observe([_Snap("d", "B", True)])
        dog.reset()
        # The clock restarts from the first observation after the reset, so a
        # fresh silence is not immediately reported as an old outage.
        self.assertEqual(dog.observe([_Snap("d", "B", False)]), [])
        self.assertEqual(len(dog.observe([_Snap("d", "B", False)])), 1)'''
assert old in t
p.write_text(t.replace(old, new, 1), encoding='utf-8')
print('reset test corrected')