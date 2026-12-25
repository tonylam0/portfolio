import gzip, subprocess, sys
from pathlib import Path
from PIL import Image

tex, work, out = map(Path, sys.argv[1:4]); out.mkdir(parents=True, exist_ok=True)


def save(im, name, q): im.convert("RGB").save(out / f"{name}.webp", quality=q, method=6, use_sharp_yuv=q > 90)


def fit(im, w): return im if im.width <= w else im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)


for a in ("room", "curtain", "left", "books", "right"):
    im = Image.open(work / f"{a}.png"); save(im, a, 82); save(fit(im, 2048), f"{a}-sm", 80)
    off = Image.open(work / f"{a}-off.png"); wall = a == "room"; save(fit(off, 3072), f"{a}-off", 94 if wall else 84); save(fit(off, 2048), f"{a}-off-sm", 94 if wall else 80)
save(Image.open(tex / "city.png"), "city", 78)
for p in list(tex.glob("cover_*.png")) + list(tex.glob("spine_*.png")):
    if not p.stem.endswith("_crime"): save(fit(Image.open(p), 700 if p.stem[0] == "c" else 2000), p.stem, 82)
subprocess.run(["npx", "-y", "gltfpack@1.2.0", "-i", work / "desk.glb", "-o", work / "packed.glb", "-cc", "-kn", "-km", "-kv", "-vpf", "-vtf"], check=True)
(out / "desk.bin").write_bytes(gzip.compress((work / "packed.glb").read_bytes(), 9, mtime=0))
for f in sorted(out.iterdir()): print(f"{f.stat().st_size / 1024:8.0f} KB  {f.name}")
