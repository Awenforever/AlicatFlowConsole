
"""Grid label must be the category only; list keeps the full sentence."""
import os, re, sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
sample = [
    "流量偏差 45.2%（超出 ±2%）",
    "气体不一致：期望 CH4（列声明/设备设置） / 设备回读 N2",
    "疑似供气异常：实际仅 70% 设定值；检查气瓶/供气压力",
    "通讯异常：timeout",
    "设备故障：OVR",
]
def head(line):
    text = re.split(r"[：:（(]", line or "")[0].strip()
    return re.sub(r"\s*[-+]?\d+(?:[.,]\d+)?\s*%?$", "", text).strip()
for s in sample:
    print(repr(s), "->", repr(head(s)))
