
import re
t = open(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\alicat_console\ui\icons.py", encoding="utf-8").read()
names = sorted(set(re.findall(r'name == "([a-z0-9-]+)"', t)))
print(names)
