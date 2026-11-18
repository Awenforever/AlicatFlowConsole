from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'tools' / 'build_rig_config.py'
t = p.read_text(encoding='utf-8')
t = t.replace('id="ch4_fuel", label="CH4 燃料 (MC-L-500)"', 'id="SN565229", label="S/N 565229 · MC-L-500"')
t = t.replace('id="he_diluent", label="He 稀释 (2 SLPM)"', 'id="SN66740", label="S/N 66740 · MC-2SLPM-D"')
t = t.replace('id="air_coflow", label="Air 伴流 (250 SLPM)"', 'id="SN61953", label="S/N 61953 · MCR-250SLPM"')
p.write_text(t, encoding='utf-8')
print('generator ids now serials')