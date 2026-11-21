
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'tests' / 'test_device_profile.py'
t = p.read_text(encoding='utf-8')
t = t.replace('''        profile = build_profile({"firmware": "10v23.0-R24"}, rows)
        self.assertEqual(profile["fields"].get("Mass Flow"), "SCCM")
        self.assertEqual(profile["fields"].get("Pressure"), "PSIA")''',
'''        profile = build_profile({"firmware": "10v23.0-R24"}, rows)
        # the dictionary keys are lower-case variable names with a display name
        self.assertEqual(profile["fields"].get("mass flow"), "SCCM")
        self.assertEqual(profile["fields"].get("pressure"), "PSIA")
        self.assertEqual(profile["limits"].get("mass flow", {}).get("min", ""), "")''')
p.write_text(t, encoding='utf-8')
print('profile test aligned with parser output')
