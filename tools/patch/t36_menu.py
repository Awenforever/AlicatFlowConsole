from pathlib import Path
root = Path('E:/__VIVE__/Documents/deepseek-harness/default-workspace/alicat-flow-console')
p = root / 'alicat_console' / 'ui' / 'main_window.py'
t = p.read_text(encoding='utf-8')
old = '        gases = ["CH4", "C2H4", "N2", "Air", "CO2", "Ar", "H2", "O2", "He"]'
new = "\n".join([
    "        # Not a hand-written list: FlowVision ships the gas table and",
    "        # gases.gas_names() reads it when it is installed.",
    "        from ..gases import gas_catalogue_source, gas_names",
    "",
    "        gases = gas_names()",
])
assert old in t, "gas list anchor"
t = t.replace(old, new, 1)
old2 = "        if current not in gases:"
new2 = "        if current and current not in gases:"
assert old2 in t
t = t.replace(old2, new2, 1)
p.write_text(t, encoding='utf-8')
print('gas menu reads the catalogue')