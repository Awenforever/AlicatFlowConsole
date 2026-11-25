from pathlib import Path
ROOT = Path(r'E:\\__VIVE__\\Documents\\deepseek-harness\\default-workspace\\alicat-flow-console')
docs = ROOT / 'docs'

final_list = docs / 're-flowvision' / '01-final-list.md'
t = final_list.read_text(encoding='utf-8')
t = t.replace('| H3 | FPS 单位写（仅 10v23 的 B） | 写 SLPM 后 LS/`??D*` 回读一致；GP07 被拒绝且无副作用 |', '| H3 | ~~FPS 单位写~~ | **作废**：操作员确认所有机型都没有“写单位”能力，设备单位固定；软件显示单位只做换算 |')
t = t.replace('- 单位命令无出处（`$$<UNIT>`）——改为 FPS + 固件闸门。', '- 单位命令无出处（`$$<UNIT>`）；操作员确认**设备根本没有写单位能力**，FPS 也不再使用，设备单位固定，软件只做显示换算。')
t = t.replace('| 单位写 | **移除设备侧写单位**，只做软件换算；`change_units` 只接受“设备已是该单位”的情况，其余明确拒绝并说明 |', '| 单位写 | **设备没有该能力**（不是退役）：所有机型单位固定；软件显示单位可任意设置，下发前换算回设备单位 |')
t += '''

## 6. 单位策略（2026-11-25 操作员确认，不要再翻案）

- **任何 Alicat 设备都不支持写单位**；不存在 FPS/Modbus 65300 的可用路径。设备单位始终是出厂单位。
- 软件里的单位可以任意调整，那只是**显示与换算**；每一条下发值在发送前先换算成设备单位。
- 单位不同不写设备、不弹“改单位”入口；绑定来源列时把“声明→设备”的倍率记入 mapping.scale，由软件换算。
- 气体寄存器：10v23（B/CH4）用 **125**；GP07（A/He、E/Air）用 **46**。改气体后必须回读数据帧确认。
'''
final_list.write_text(t, encoding='utf-8')

cap = docs / 'RIG-CAPABILITY.md'
c = cap.read_text(encoding='utf-8')
c += '''

## 单位与气体（2026-11-25 真机结论，取代上文 FPS 段）

- **单位**：所有设备都不支持写单位；FPS/65300 路径不可用。设备单位固定，软件显示单位仅换算；下发值一律先换算成设备单位。
- **气体**：三台都能改。10v23（B）用寄存器 **125**；GP07（A/E）用寄存器 **46**。写后回读数据帧验证（B: CH4→N2→CH4；A: He→N2→He；E: Air→N2→Air 均通过）。
'''
cap.write_text(c, encoding='utf-8')

ui = docs / 'UI-遗留项.md'
u = ui.read_text(encoding='utf-8')
u = u.replace('设备侧单位写入**退役**，软件换算（已提交）。', '设备侧写单位**不存在**（所有机型都不支持）；软件显示单位任意设置，下发前按设备单位换算。')
u += '''

### 单位/气体真机复核（2026-11-25 14:35）

- H2 全部 PASS：B(CH4→N2→CH4)、A(He→N2→He)、E(Air→N2→Air)，帧回读一致。
- 气体寄存器按固件分：10v23=125，GP07=46（此前统一用 125 是 A/E 失败的原因）。
- 单位：三台均无写单位能力；代码里 `set_units` 改为显式拒绝，显示单位只走软件换算。
'''
ui.write_text(u, encoding='utf-8')
print('docs corrected')
