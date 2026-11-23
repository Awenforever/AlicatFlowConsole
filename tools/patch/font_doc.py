from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
p = ROOT / 'docs' / 'UI-遗留项.md'
t = p.read_text(encoding='utf-8')
t += '''

## 字体嵌入（2026-11-23 合并）

- 合并 fix/macos-font-paths（7df7f11）：`.app` 内从 `Contents/Resources` 探测字体；`assets/fonts` 注册全部 ttf；CJK 栈首选 `Invictus Sans SC`（6 个字重）。
- Windows 验证：`tests/test_font_paths.py` 4/4、相关 UI 测试 14 项通过；打包后 `_internal/assets/fonts` 共 9 个字体（63.8 MB）；exe 截图正常。
- 体积：assets/fonts 63.8 MB；dist 161.1 MB；zip 82.9 MB（原约 45 MB）。如要减重可只留 Regular/Medium（约 -44 MB）。
- **macOS 真机打包验收未做**：当前环境没有 Mac/Apple 硬件。验收项：`.app/Contents/Resources/assets/fonts` 含 6 个 ttf；stderr 无 `alicat: could not register bundled font(s)`；界面中文使用 Invictus Sans SC。
'''
p.write_text(t, encoding='utf-8')
print('font merge documented')
