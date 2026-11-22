from pathlib import Path
p = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console') / 'docs' / '待修复清单-网格放大与高分屏.md'
t = p.read_text(encoding='utf-8')
t += '''
## 12. 第七轮（2026-11-22 10:35）

- 迷你对盘与满量程文字的关系：我之前的“间距 1px”算的是**控件矩形**，而表盘是 240° 弧，实际画到控件高度的约 0.98（弧端在 sin60 处），所以真实视觉间距与控件间距不同。改为按**绘制边缘**定位：弧端与文字顶保持 `max(3, 4*s)` px。基准线实测 VISUAL gap = +3.1px；新增回归测试断言 0 ≤ gap < 12。
- 字体：极连云可用后从 jsDelivr 下载 Inter（400/500/600，SIL OFL）到 `assets/fonts`，打包进 exe；字体栈 Inter → SF Pro → Segoe UI Variable。渲染按 macOS Core Text 的方式近似：**关闭 hinting + 灰度抗锯齿**（`PreferNoHinting` + `NoSubpixelAntialias`），字距 -0.1px。
- 打包自检：`dist/.../exe --demo --screenshot` 出图，Inter 已生效（`runtime/exe-inter.png`）。
'''
p.write_text(t, encoding='utf-8')
print('round7 recorded')