from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'tests' / 'test_round22.py'
t = p.read_text(encoding='utf-8')
t = t.replace('mapping = MappingConfig(device_id="d", sheet="S", column="G",', 'mapping = MappingConfig(device_id="d", column="G",')
p.write_text(t, encoding='utf-8')
print('fixed')