import sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, uniform_filter1d

rng = np.random.default_rng(5)
photo = Image.open(Path(__file__).parent / "art" / "roanoke.jpg").convert("RGB")
k = photo.width / 2324
X0, Y0, CW = 370, 335, 1590
W, H = 2048, 1536
im = photo.crop([round(v * k) for v in (X0, Y0, X0 + CW, Y0 + CW * .75)]).resize((W, H), Image.LANCZOS)
row = lambda y: (y - Y0) / (CW * .75)
c = (np.asarray(im, np.float32) / 255) ** 2.2
v = np.linspace(0, 1, H, dtype=np.float32)[:, None]
u = np.linspace(0, 1, W, dtype=np.float32)[None]
soft = lambda a, s: np.stack([gaussian_filter(a[..., i], s) for i in range(3)], -1)


def noise(scale_x, scale_y, octaves=5):
    out = np.zeros((H, W), np.float32)
    for o in range(octaves):
        n = gaussian_filter(rng.normal(size=(H, W)).astype(np.float32), (scale_y / 2 ** o, scale_x / 2 ** o), mode="wrap")
        out += n / n.std() / 1.8 ** o
    return out / out.std()


lum = c @ np.array([.2126, .7152, .0722], np.float32)
blue = np.clip((c[..., 2] - np.maximum(c[..., 0], c[..., 1])) / (c[..., 2] + 1e-4) * 1.6, 0, 1)[..., None]
grey = (lum * 1.5 + c[..., 2] * .34)[..., None] * np.array([.74, .95, 1.0], np.float32)
c = c * (1 - blue) + grey * blue
c = c / (1.04 - .98 * np.clip(c, 0, 1))

town = np.clip((v - row(880)) / .10, 0, 1)
hot = np.clip(c - .55, 0, 10)
streak = np.zeros_like(c)
for n, w in ((14, .6), (40, .4)):
    streak += w * np.roll(uniform_filter1d(hot, n, axis=0), n // 2, axis=0)
broken = np.clip(.75 + .55 * noise(26, 3, 3), .1, 1.8)[..., None]
c += soft(streak, 1.1) * broken * town[..., None] * .16

far = np.clip((row(1250) - v) / (row(1250) - row(640)), 0, 1) ** 1.5
air = 1 - np.exp(-(.07 + .95 * far) * (1 + .16 * noise(260, 60, 4)))
glow = np.array([.028, .036, .038], np.float32) + np.exp(-((v - row(800)) / .16) ** 2)[..., None] * np.array([.030, .024, .013], np.float32)
c = c * (1 - air[..., None]) + glow * air[..., None]

n = noise(230, 60, 6)
base = row(560) + .030 * noise(190, 40, 3)
cloud = np.clip((base + .075 - v) / .15, 0, 1); cloud = (cloud * cloud * (3 - 2 * cloud))[..., None]
shade = np.clip(.5 + .24 * n + .5 * (v / row(560)) * .5, 0, 1.3)[..., None]
sky = np.array([.014, .020, .026], np.float32) * (1 - shade) + np.array([.058, .072, .078], np.float32) * shade
sky += np.exp(-((v - row(600)) / .13) ** 2 - ((u - .42) / .42) ** 2)[..., None] * np.array([.034, .026, .013], np.float32)
c = c * (1 - cloud) + sky * cloud

hot = np.clip(c - .6, 0, 9)
c = soft(c, .8) + .12 * soft(hot, 5) + .07 * soft(hot, 20) + .06 * soft(hot, 80)
c *= .92
c = np.clip(c * 1.04 / (1 + .98 * c), 0, 1) ** (1 / 2.2) * 255
Image.fromarray((c + rng.normal(0, 1.1, c.shape)).clip(0, 255).astype("uint8")).save(sys.argv[1])
