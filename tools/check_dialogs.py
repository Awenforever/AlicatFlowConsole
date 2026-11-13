
t = open(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\dialogs.py", encoding="utf-8").read()
print("len", len(t))
print("mojibake", "锛" in t)
print("cn ok", "设备设置" in t or "诊断" in t)
print("classes", [l for l in t.splitlines() if l.startswith("class ")])
print("import line", [l for l in t.splitlines() if "device_dialog" in l])
