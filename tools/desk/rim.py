import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

path, out = sys.argv[1:3]
im = Image.open(path).convert("RGB"); k = 4
box = (380, 200, 1240, 1300)
part = im.crop(box); w, h = part.size
mask = Image.new("L", (w * k, h * k)); d = ImageDraw.Draw(mask)
at = lambda x, y: ((x - box[0]) * k, (y - box[1]) * k)
d.rounded_rectangle([*at(426, 230), *at(2600, 2000)], 46 * k, fill=255)
d.rounded_rectangle([*at(445, 250), *at(2600, 2000)], 36 * k, fill=0)
m = np.asarray(mask.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(.6))).astype(float)[..., None] / 255
a = np.asarray(part).astype(float); l = (a @ [.3, .59, .11])[..., None]
soft = np.where(l > 62, 62 + (l - 62) * .24, l)
warm = 1 + np.clip((l - 62) / 120, 0, 1) * np.array([.16, -.02, -.34])
im.paste(Image.fromarray(np.clip(a * (1 + m * (soft / np.maximum(l, 1) * warm - 1)), 0, 255).round().astype("uint8")), box[:2])
im.save(out)
