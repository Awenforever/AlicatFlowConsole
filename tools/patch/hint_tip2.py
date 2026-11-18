
from pathlib import Path
root = Path(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
p = root / "alicat_console" / "ui" / "main_window.py"
text = p.read_text(encoding="utf-8")
old = """            self.alert.setToolTip(
                hint_text + "\\n\\n"
                "由绝压与温度按理想气体推算（参考状态 0 °C、1 atm），"
                "不是设备直接测量的量。\\n"
                "若该表以 25 °C 为标况，同一工况下该比值约为 1.031 而非 0.945。\\n"
                "通气后可用设备自身 CCM 与 SCCM 之比核对。"
            )"""
new = """            self.alert.setToolTip(
                hint_text + "\\n\\n"
                "「实测」= 设备同一帧报的 体积流量 ÷ 质量流量，没有额外假设。\\n"
                "「推算」= 由绝压与温度按理想气体算出（参考 0 °C、1 atm）；"
                "两者相差超过 3% 时才一并显示。\\n"
                "Re 与比值都是无量纲量。"
            )"""
assert old in text, "tooltip anchor"
text = text.replace(old, new, 1)
p.write_text(text, encoding="utf-8")
print("tooltip explains 实测 vs 推算")
