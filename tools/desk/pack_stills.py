import sys
from pathlib import Path
from PIL import Image

src, out = map(Path, sys.argv[1:3])
for p in sorted(src.glob("shot_*.png")):
    im = Image.open(p).convert("RGB")
    im.save(out / f"{p.stem}.webp", quality=84, method=6)
    im.resize((min(im.width, 1400), round(min(im.width, 1400) * im.height / im.width)), Image.LANCZOS).save(out / f"{p.stem}-sm.webp", quality=80, method=6)
