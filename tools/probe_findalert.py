
"""Find grid frames whose card area carries the pink/red alert strip."""
import sys
from pathlib import Path
from PIL import Image

root = Path(sys.argv[1])
# Card area of the right panel, below the setpoint row, per the 1920x1080 layout
BOX = (1040, 240, 1620, 600)
hits = []
for path in sorted(root.glob("s-*.png")):
    img = Image.open(path).convert("RGB")
    crop = img.crop(BOX)
    pink = 0
    for r, g, b in crop.getdata():
        if r > 240 and 225 < g < 245 and 225 < b < 245:   # #FEECEC / #FEF3E2 family
            pink += 1
    if pink > 400:
        hits.append((path.name, pink))
print("frames with an alert strip:", len(hits))
for name, n in hits[:12]:
    print(" ", name, n)
