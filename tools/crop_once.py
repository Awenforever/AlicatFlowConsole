
from PIL import Image
src = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\grain-strip.png"
img = Image.open(src)
# frame 4 (index 3) at 4x, cropped to the dial
box = (3 * 260 + 10, 30, 3 * 260 + 250, 200)
img.crop(box).resize(((box[2]-box[0])*4, (box[3]-box[1])*4), Image.LANCZOS).save(
    r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\grain-zoom.png")
print("ok")
