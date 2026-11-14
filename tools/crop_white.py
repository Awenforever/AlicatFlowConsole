
from PIL import Image
src = r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\grain-strip.png"
img = Image.open(src)
# frame 4 of the strip (each frame 260 wide), zoom hard on the upper-middle arc
fx = 3 * 260
box = (fx + 90, 30, fx + 200, 100)
crop = img.crop(box)
crop = crop.resize((crop.width * 8, crop.height * 8), Image.NEAREST)
crop.save(r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\.vm22\grain-white.png")
print("saved", crop.size)
