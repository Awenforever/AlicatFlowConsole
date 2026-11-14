
from PIL import Image
src = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\dlg-device2.png"
img = Image.open(src)
for name, box in (("measure", (600, 330, 830, 375)), ("source", (150, 430, 420, 480))):
    crop = img.crop(box)
    crop = crop.resize((crop.width * 4, crop.height * 4), Image.NEAREST)
    crop.save(rf"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\cmp-{name}.png")
print("ok")
