from PIL import Image
src = r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\runtime\rig-diameter.png'
img = Image.open(src)
crop = img.crop((1010, 175, 1890, 330)).resize((1760, 310))
out = r'E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console\docs\screens\velocity-card.png'
crop.save(out)
print('saved', out)