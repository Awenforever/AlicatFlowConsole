
from pathlib import Path

ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'build.ps1'
t = p.read_text(encoding='utf-8-sig')
old = '& ".venv\\Scripts\\python.exe" -m PyInstaller --noconfirm --clean --windowed --name AlicatFlowConsole --onedir --add-data "assets;assets" run_app.py'
assert old in t, 'build line'
new = ('# Collect every module of our own package: the window is imported lazily\n'
       '# inside main(), and one analysis pass produced a dist without the ui\n'
       '# package (the exe then died with ModuleNotFoundError on start).\n'
       '& ".venv\\Scripts\\python.exe" -m PyInstaller --noconfirm --clean --windowed --name AlicatFlowConsole --onedir --add-data "assets;assets" --collect-submodules alicat_console run_app.py')
t = t.replace(old, new, 1)
p.write_text(t, encoding='utf-8-sig')
print('build collects all submodules')
