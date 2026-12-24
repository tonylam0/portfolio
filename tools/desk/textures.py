import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
from scipy.ndimage import find_objects, gaussian_filter, grey_dilation, label, map_coordinates

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from layout import BOOKS, KEY_AREA, READING, keycaps

ART, OUT = HERE / "art", Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
SUP = "/System/Library/Fonts/Supplemental/"
rng = np.random.default_rng(7)


def font(name, size, index=0):
    for base in (SUP, "/System/Library/Fonts/"):
        if Path(base + name).exists():
            return ImageFont.truetype(base + name, size, index=index)
    raise FileNotFoundError(name)


def paper(w, h, rgb, amount=3.0):
    n = gaussian_filter(rng.normal(size=(h, w)), 0.8) * 1.6 + gaussian_filter(rng.normal(size=(h, w)), 24) * 30
    return np.clip(np.array(rgb, float)[None, None] + n[..., None] * amount, 0, 255)


def quad(img, corners, size):
    w, h = size
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    m, b = [], []
    for (x, y), (u, v) in zip(src, corners):
        m += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        b += [u, v]
    return img.transform(size, Image.PERSPECTIVE, np.linalg.solve(np.array(m, float), b), Image.BICUBIC)


def ink_of(img, sigma, lo, hi):
    g = np.asarray(img.convert("L"), float)
    small = img.convert("L").resize((img.width // 8, img.height // 8)).filter(ImageFilter.MaxFilter(15))
    bg = np.asarray(small.filter(ImageFilter.GaussianBlur(sigma)).resize(img.size, Image.BICUBIC), float)
    return np.clip((hi - g / bg) / (hi - lo), 0, 1)


def journal():
    img = Image.open(ART / "journal.jpg").convert("RGB")
    k = img.width / 1050
    p = lambda *c: [(x * k, y * k) for x, y in c]
    W, H = 1024, 1366
    left = quad(img, p((34, 411), (532, 407), (538, 1087), (12, 1096)), (W, H))
    right = quad(img, p((532, 407), (1026, 403), (1046, 1083), (538, 1087)), (W, H))
    ink = np.concatenate([ink_of(left, 6, .42, .74), ink_of(right, 6, .42, .74)], 1)
    ink[:14] = 0
    ink[-90:, :90] = ink[-90:, -90:] = 0
    ink[:, :6] = ink[:, -40:] = ink[-20:] = 0
    ink[:, W - 14:W + 14] = 0
    base = paper(2 * W, H, (243, 238, 226))
    out = base * (1 - ink[..., None]) + np.array([24, 21, 20]) * ink[..., None]
    x = np.abs(np.arange(2 * W) - W) / W
    out *= (1 - .22 * np.exp(-x / .035))[None, :, None]
    Image.fromarray(out.astype("uint8")).save(OUT / "journal.png")


def ripped():
    W, H = 1400, 860
    src = Image.open(ART / "vividly.png").convert("RGBA")
    flat = Image.new("RGBA", src.size, "white"); flat.alpha_composite(src); src = flat.convert("L")
    sx, sy = src.width / 1500, src.height / 500
    crop = lambda a, b, c, d: ImageOps.invert(src.crop((int(a * sx), int(b * sy), int(c * sx), int(d * sy))))
    one, two = crop(130, 180, 868, 325), crop(895, 175, 1375, 325)
    ink = Image.new("L", (W, H))
    one = one.resize((880, int(880 * one.height / one.width)), Image.LANCZOS)
    two = two.resize((1060, int(1060 * two.height / two.width)), Image.LANCZOS)
    ink.paste(one, (170, 235)); ink.paste(two, (150, 415))
    ink = np.asarray(ink, float) / 255

    def walk(n, scale, sm):
        return gaussian_filter(rng.normal(size=n), sm) * scale * np.sqrt(sm)
    x = np.arange(W)
    top = np.interp(x, [0, 220, 420, 620, 900, 1150, W], [40, 34, 95, 172, 178, 205, 200]) + walk(W, 9, 14) + walk(W, 3, 3)
    y = np.arange(H)
    right = np.interp(y, [0, 220, 430, 640, H], [1350, 1345, 1362, 1352, 1372]) + walk(H, 6, 12) + walk(H, 2.5, 2.5)
    yy, xx = np.mgrid[:H, :W]
    mask = (yy > top[None]) & (xx < right[:, None]) & (xx > 14 + .012 * yy) & (yy < H - 16 - .01 * xx)
    r = 60
    cx, cy = 24 + r, H - 20 - r
    mask &= ~((xx < cx) & (yy > cy) & ((xx - cx) ** 2 + (yy - cy) ** 2 > r * r))
    base = paper(W, H, (238, 233, 222), 3.4)
    edge = np.minimum(yy - top[None], right[:, None] - xx)
    fibre = np.clip(1 - edge / (15 + 7 * gaussian_filter(rng.normal(size=(H, W)), 5) * 9), 0, 1)[..., None]
    out = base * (1 - ink[..., None]) + np.array([20, 18, 18]) * ink[..., None]
    out = out * (1 - fibre) + np.array([255, 252, 246]) * fibre
    Image.fromarray(np.dstack([out, mask * 255.]).astype("uint8")).save(OUT / "ripped.png")
    pts = [(24 + .012 * yv, yv) for yv in range(int(top[24]) + 4, cy, 60)]
    pts += [(cx - r * np.cos(a), cy + r * np.sin(a)) for a in np.linspace(0, np.pi / 2, 7)]
    pts += [(xv, H - 18 - .01 * xv) for xv in range(cx + 60, 1330, 90)]
    pts += [(right[yv] - 1, yv) for yv in range(H - 34, int(top[1340]) + 6, -9)]
    pts += [(xv, top[xv] + 1) for xv in range(1340, 24, -9)]
    json.dump([[float(a) / W, 1 - float(b) / H] for a, b in pts], open(OUT / "ripped.json", "w"))


def wobble(a, amp, sm):
    h, w = a.shape
    dx, dy = (gaussian_filter(rng.normal(size=(h, w)), sm) * sm * 3.5 * amp for _ in range(2))
    yy, xx = np.mgrid[:h, :w]
    return map_coordinates(a, [yy + dy, xx + dx], order=1)


def write(ink, lines, f, step, spread=.045, turn=3.0, track=.93):
    pad = int(f.size)
    for line, x, y in lines:
        for ch in line:
            size = f.size * (1 + rng.normal() * spread)
            g = Image.new("L", (pad * 3, pad * 3))
            ImageDraw.Draw(g).text((pad, pad), ch, 255, f.font_variant(size=size))
            g = g.rotate(rng.normal() * turn, Image.BICUBIC, center=(pad * 1.3, pad * 1.9))
            ink.paste(Image.new("L", g.size, 255), (int(x - pad), int(y - pad + pad * .4 + rng.normal() * step)), g)
            x += f.getlength(ch) * track + rng.normal() * f.size * .02 + (f.size * .07 if ch == " " else 0)
    return np.asarray(ink, float) / 255


def notes():
    W, H = 1540, 1210
    hand = np.asarray(Image.open(ART / "handwriting.png").convert("L"), np.float32) / 255
    marks, count = label(hand > .25, np.ones((3, 3))); spots = find_objects(marks); ink = np.zeros((H, W), np.float32)
    for (x0, y0, x1, y1), (px, py) in (((0, 0, 450, 190), (130, 240)), ((450, 0, 986, 190), (120, 430)), ((0, 740, 430, 905), (860, 240)), ((430, 740, 986, 905), (840, 430)), ((0, 905, 986, 1053), (850, 650))):
        keep = np.zeros(count + 1, bool)
        for i, (v, u) in enumerate(spots, 1):
            cy, cx = (v.start + v.stop) / 2, (u.start + u.stop) / 2
            keep[i] = x0 <= cx < x1 and y0 <= cy < y1
        word = hand * grey_dilation(keep[marks].astype(np.float32), size=(5, 5)); v, u = np.nonzero(word > .1)
        word = Image.fromarray((word[v.min():v.max() + 1, u.min():u.max() + 1] * 255).astype("uint8")); word = np.asarray(word.resize((int(word.width * 1.25), int(word.height * 1.25)), Image.LANCZOS), np.float32) / 255
        h, w = word.shape; ink[py:py + h, px:px + w] = np.maximum(ink[py:py + h, px:px + w], word)
    ink = np.clip(gaussian_filter(ink, .8) * 1.1, 0, 1)
    out = paper(W, H, (240, 232, 212), 3.2)
    out = out * (1 - ink[..., None]) + np.array([26, 28, 44]) * ink[..., None]
    x = np.abs(np.arange(W) - W / 2) / (W / 2)
    out *= (1 - .3 * np.exp(-x / .03))[None, :, None]
    Image.fromarray(out.astype("uint8")).save(OUT / "notes.png")


def goals():
    W, H = 1300, 1000
    out = paper(W, H, (243, 240, 230), 2.6)
    yy, xx = np.mgrid[:H, :W]
    rule = np.zeros((H, W))
    for y in range(255, H, 118):
        rule = np.maximum(rule, np.clip(1.9 - np.abs(yy - y), 0, 1))
    red = np.clip(2.1 - np.abs(xx - 165), 0, 1)
    out = out * (1 - .55 * rule[..., None]) + np.array([112, 152, 190]) * .55 * rule[..., None]
    out = out * (1 - .55 * red[..., None]) + np.array([205, 84, 92]) * .55 * red[..., None]
    hand = str(OUT / "ph" / "NothingYouCouldDo.ttf")
    ink = write(Image.new("L", (W, H)), [("2027 goals", 330, 95)], ImageFont.truetype(hand, 128), 5, .04, 2.2, .95)
    body = write(Image.new("L", (W, H)), [("- 100,000 followers", 195, 360), ("on Instagram", 285, 478), ("- 10K users on", 190, 596), ("Marginplace", 290, 714)],
                 ImageFont.truetype(hand, 92), 5, .05, 2.6, .95)
    ink = np.maximum(ink, body)
    ink = np.clip(gaussian_filter(wobble(ink, 1.5, 14), .7) * 1.5, 0, 1)
    ink *= np.clip(.88 + gaussian_filter(rng.normal(size=ink.shape), 5) * 1.8, .5, 1)
    out = out * (1 - ink[..., None]) + np.array([24, 36, 92]) * ink[..., None]
    for x, s in ((W * .5, 1),):
        out *= (1 - .10 * s * np.exp(-((xx - x) / 5.) ** 2) + .04 * np.exp(-((xx - x - 9) / 6.) ** 2))[..., None]
    Image.fromarray(out.clip(0, 255).astype("uint8")).save(OUT / "goals.png")


COVER = {"vagabond": "vagabond.jpg", "goggins": "goggins.jpg", "vinland": "vinland.jpg", "1984": "1984.jpg",
         "frankenstein": "frankenstein.jpg", "kingdom": "kingdom.jpg"}


def key_out(im, pick):
    a = np.asarray(im.convert("RGB"), float) / 255
    alpha = Image.fromarray((np.clip(pick(a[..., 0], a[..., 1], a[..., 2]), 0, 1) * 255).astype("uint8"))
    im = im.convert("RGBA"); im.putalpha(alpha)
    return im


def flatten(name, corners, size):
    w, h = size
    rows = []
    for (u, v), (x, y) in zip(((0, 0), (w, 0), (w, h), (0, h)), corners):
        rows += [[u, v, 1, 0, 0, 0, -x * u, -x * v], [0, 0, 0, u, v, 1, -y * u, -y * v]]
    k = np.linalg.solve(np.array(rows, float), np.array(corners, float).ravel())
    return Image.open(ART / name).convert("RGB").transform(size, Image.PERSPECTIVE, tuple(k), Image.BICUBIC)


def smooth(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def vagabond_spine(W, H):
    w, h = H, W
    a = np.asarray(flatten("vagabond_spine.png", ((147, 451), (461, 464), (442, 2089), (107, 2094)), (w, h)), float) / 255
    y = np.mgrid[:h, :w][0] / h
    blocks = np.linspace(0, 1, 13)
    white = np.stack([np.interp(y, (blocks[1:] + blocks[:-1]) / 2, gaussian_filter([np.percentile(a[int(p * h):int(q * h), int(.12 * w):int(.88 * w), c], 93) for p, q in zip(blocks, blocks[1:])], 2)) for c in range(3)], -1)
    page = np.clip((a / white - .17) / .81, 0, 1)
    red = smooth(page[..., 0] - page[..., 1:].mean(-1), .10, .30)[..., None] * (y < .36)[..., None]
    grey = page.mean(-1, keepdims=True)
    ink = np.clip(.055 + .915 * grey, 0, 1) * np.array((1, .985, .955))
    page = ink * (1 - red) + np.clip(page * np.array((.94, .5, .5)) + np.array((0, .045, .075)), 0, 1) * red
    im = Image.fromarray((np.clip(page, 0, 1) * 255).astype("uint8")).filter(ImageFilter.UnsharpMask(1.6, 55, 2))
    return im.rotate(90, expand=True)


def spines():
    for bid, w, h, t, *_ in BOOKS:
        cover = Image.open(ART / COVER[bid]).convert("RGB")
        cover = cover.resize((int(1200 * w / h), 1200), Image.LANCZOS) if bid == "1984" else ImageOps.fit(cover, (int(1200 * w / h), 1200), Image.LANCZOS)
        cover.save(OUT / f"cover_{bid}.png")
        cw, ch = cover.size
        W, H = 2000, int(2000 * t / h)
        sp = Image.new("RGB", (W, H)); d = ImageDraw.Draw(sp)

        def text(s, x, f, size, fill, dy=0, anchor="lm", index=0):
            d.text((x * W, H / 2 + dy * H), s, fill=fill, font=font(f, int(size * H), index), anchor=anchor)

        def art(box, x, height, pick=None, rot=0):
            im = Image.open(ART / COVER[bid]).convert("RGB")
            iw, ih = im.size
            im = im.crop((int(box[0] * iw), int(box[1] * ih), int(box[2] * iw), int(box[3] * ih)))
            if pick: im = key_out(im, pick)
            if rot: im = im.rotate(rot, expand=True)
            hh = int(height * H)
            im = im.resize((int(im.width * hh / im.height), hh), Image.LANCZOS)
            sp.paste(im, (int(x * W), (H - hh) // 2), im if pick else None)
            return im.width / W

        if bid == "vagabond":
            sp.paste(vagabond_spine(W, H))
        elif bid == "goggins":
            sp.paste(flatten("goggins_spine.png", ((99, 786), (2138, 803), (2138, 1001), (97, 964)), (W, H)))
        elif bid == "vinland":
            y, x = np.mgrid[:H, :W]
            u = x / W
            tone = np.stack([np.interp(u, (0, .25, .6, 1), c) for c in ((22, 16, 15, 14), (104, 96, 74, 66), (168, 150, 112, 98))], -1)
            mottled = gaussian_filter(rng.normal(size=(H, W)), 3) * 26 + gaussian_filter(rng.normal(size=(H, W)), (9, 60)) * 160 + gaussian_filter(rng.normal(size=(H, W)), 40) * 420
            tone = tone * (1 + np.clip(mottled, -26, 34)[..., None] / 100)
            tone *= (1 - .35 * np.abs(y / H * 2 - 1) ** 6)[..., None]
            sp.paste(Image.fromarray(tone.clip(0, 255).astype("uint8")))
            band = int(W * .030)
            for k in range(0, H, 22):
                d.line([(band, k), (band, k + 16), (band + 14, k + 16), (band + 14, k + 6), (band + 7, k + 6)], fill=(120, 178, 206), width=3)
            for e in (band - 9, band + 22): d.line([(e, 0), (e, H)], fill=(120, 178, 206), width=3)

            def upright(s, x, y, f, size, fill, index=0):
                g = Image.new("L", (H * 2, H * 2)); ImageDraw.Draw(g).text((H, H), s, 255, font=font(f, int(size * H), index), anchor="mm")
                g = g.rotate(90)
                sp.paste(Image.new("RGB", g.size, fill), (int(x * W) - H, int(y * H) - H), g)
            wing = [(.078, .20), (.078, .80), (.112, .70), (.112, .30)]
            d.polygon([(a * W, b * H) for a, b in wing], fill=(244, 247, 248))
            upright("KC", .095, .5, "Futura.ttc", .23, (14, 22, 30), 2)
            upright("KODANSHA", .130, .5, "DIN Condensed Bold.ttf", .14, (244, 247, 248)); upright("COMICS", .148, .5, "DIN Condensed Bold.ttf", .14, (244, 247, 248))
            shade = lambda r, g, b: (np.minimum(r, g) - .72) * 5
            a = art((.23, .68, .79, .80), .180, .42, shade)
            art((.32, .80, .69, .925), .200 + a, .42, shade)
            c = (.722 * W, .5 * H)
            for q, (ox, oy, ra, rb) in enumerate(((-.020, -.17, .013, .13), (-.020, .06, .015, .15), (-.016, .22, .010, .10), (.020, -.20, .012, .11), (.022, -.02, .014, .14), (.020, .18, .013, .12))):
                t = np.linspace(0, 5.4, 60) + q * 1.3
                d.line(list(zip(c[0] + W * (ox + ra * (1 - t * .05) * np.cos(t)), c[1] + H * (oy + rb * (1 - t * .05) * np.sin(t)))), fill=(66, 134, 176), width=7, joint="curve")
            upright("\u00b7ONE\u00b7", .722, .5, "DIN Condensed Bold.ttf", .33, (244, 247, 248))
            text("MAKOTO", .80, "DIN Condensed Bold.ttf", .30, (244, 247, 248), dy=-.115); text("YUKIMURA", .785, "DIN Condensed Bold.ttf", .30, (244, 247, 248), dy=.115)
        elif bid == "1984":
            d.rectangle([0, 0, W, H], fill=(216, 14, 28))
            text("GEORGE ORWELL", .155, "Impact.ttf", .21, (44, 14, 16))
            title = Image.new("RGBA", (W, H), 0)
            ImageDraw.Draw(title).text((W / 2, H / 2), "NINETEEN EIGHTY-FOUR", fill=(250, 226, 172), font=font("Impact.ttf", int(H * .5)), anchor="mm")
            title = title.crop(title.getbbox()).resize((int(W * .445), int(H * .40)), Image.LANCZOS)
            sp.paste(title, (int(W * .383), int((H - title.height) / 2)), title)
            x, y, a, b = W * .938, H / 2, H * .25, H * .16
            d.ellipse([x - a, y - b, x + a, y + b], fill=(250, 226, 172)); d.ellipse([x - a * .9, y - b * .86, x + a * .9, y + b * .86], fill=(24, 16, 16))
            d.ellipse([x - a * .56, y - b * .5, x + a * .50, y + b * .5], fill=(248, 244, 232)); d.polygon([(x + a * .3, y - b * .34), (x + a * .82, y), (x + a * .3, y + b * .34)], fill=(248, 244, 232))
        elif bid == "frankenstein":
            d.rectangle([0, 0, W, H], fill=(24, 25, 24))
            text("MARY SHELLEY", .07, "Baskerville.ttc", .42, (40, 176, 120)); text("Frankenstein", .42, "Luminari.ttf", .62, (232, 226, 44))
        elif bid == "kingdom":
            edges = ((837.8, 45), (894.6, 67), (894.6, 1012.5), (837.8, 1033.5))
            side = flatten("kingdom_spine.png", edges, (H, W)).filter(ImageFilter.UnsharpMask(4, 110, 0)).rotate(90, expand=True)
            sp.paste(Image.fromarray(np.clip(np.asarray(side, float) * (1.34, 1.32, 1.24), 0, 255).astype("uint8")))
        sp.save(OUT / f"spine_{bid}.png")


def photos():
    ImageOps.fit(Image.open(ART / "igor.jpg").convert("RGB"), (1280, 1280), Image.LANCZOS).save(OUT / "igor.png")
    Image.open(ART / "oogway.jpg").convert("RGB").resize((1800, 1020), Image.LANCZOS).save(OUT / "kungfu.png")
    W, H = 540, 860
    im = Image.fromarray(paper(W, H, (240, 237, 228), 2).astype("uint8"))
    summit = Image.open(ART / "summit.jpg").convert("RGB")
    im.paste(ImageOps.fit(summit, (460, 620), Image.LANCZOS, .04, (.5, .6)), (40, 70))
    im.save(OUT / "photo.png")


def desk():
    W, H = 4096, 2048
    P = OUT / "ph"
    load = lambda k: np.asarray(Image.open(P / f"wood_table_001_{k}.jpg").convert("L").rotate(90, expand=True), np.float32)
    lum, relief = load("diff"), load("disp")
    unit = lambda a: (a - a.mean()) / a.std()
    noise = lambda sy, sx, seed: unit(gaussian_filter(np.random.default_rng(seed).normal(size=(H // 4, W // 4)).astype(np.float32), (sy / 4, sx / 4), mode="wrap"))
    big = lambda a: np.asarray(Image.fromarray(a.astype(np.float32)).resize((W, H), Image.BICUBIC))
    grain, bump = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
    tone, seam = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
    y = 0
    for k, (share, shift, sx, sy, flip) in enumerate(((.20, -.10, 300, 1500, 1), (.17, .16, 1900, 200, -1), (.215, -.02, 900, 2640, 1), (.19, -.20, 2600, 900, -1), (.225, .10, 1300, 1850, 1))):
        h = H - y if k == 4 else int(H * share)
        take = lambda a: np.take(np.take(a, np.arange(sy, sy + h) % a.shape[0], 0), np.arange(sx, sx + W) % a.shape[1], 1)[:, ::flip]
        g = take(lum); grain[y:y + h] = (g - gaussian_filter(g, 90)) / 13; bump[y:y + h] = (lambda b: (b - gaussian_filter(b, 60)) / b.std())(take(relief))
        tone[y:y + h] = shift
        if k:
            edge = np.abs(np.arange(H)[:, None] - y - big(noise(4, 260, 40 + k)[:, :])[y % H][None] * 1.1)
            seam = np.maximum(seam, np.clip(1.25 - edge / 2.3, 0, 1)); tone -= .16 * np.exp(-edge / 16)
        y += h
    smear = big(noise(9, 170, 1)); smear2 = big(noise(26, 420, 2)); cloud = big(noise(130, 210, 3)); fine = big(noise(5, 60, 4))
    dark = np.clip(smear * .6 + fine * .5 + cloud * .5 - .75, 0, 2)
    pale = np.clip(smear2 * .6 - fine * .45 + cloud * .25 - .9, 0, 2)
    t = .47 + .100 * grain + tone * .75 + .055 * cloud + .05 * smear2 - .20 * dark + .15 * pale
    marks = Image.new("L", (W, H)); d = ImageDraw.Draw(marks); q = np.random.default_rng(12)
    for _ in range(230):
        x, yy, ln, a = q.uniform(0, W), q.uniform(0, H), q.gamma(1.6, 60), q.normal(0, .5) + (q.random() < .2) * 1.2
        bend = q.normal(0, .12); pts = [(x + ln * f * np.cos(a + bend * f), yy + ln * f * np.sin(a + bend * f)) for f in np.linspace(0, 1, 7)]
        d.line(pts, fill=int(q.uniform(40, 170)), width=1 if q.random() < .85 else 2)
    scratch = np.asarray(marks.filter(ImageFilter.GaussianBlur(.6)), np.float32) / 255
    pits = Image.new("L", (W, H)); d = ImageDraw.Draw(pits)
    for _ in range(90):
        x, yy, a, b = q.uniform(0, W), q.uniform(0, H), q.gamma(2, 2.2) + 1, q.gamma(2, 1.2) + 1; d.ellipse([x - a, yy - b, x + a, yy + b], fill=int(q.uniform(70, 230)))
    pit = np.asarray(pits.filter(ImageFilter.GaussianBlur(1.6)), np.float32) / 255
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    front = np.clip(1 - (H - yy) / np.maximum(17 + 9 * fine + 6 * smear, 5), 0, 1); side = np.clip(1 - np.minimum(xx, W - xx) / np.maximum(12 + 6 * cloud, 4), 0, 1)
    worn = np.maximum(front, side * .8)
    arm = np.exp(-((yy - H * .93) / 210) ** 2) * np.exp(-((xx - W * .5) / 800) ** 2)
    t = t + .20 * worn + .05 * arm - .20 * pit + .16 * scratch
    stops = (0, .22, .45, .68, 1)
    rgb = np.stack([np.interp(t, stops, c) for c in ((26, 62, 112, 156, 200), (13, 33, 62, 95, 140), (8, 19, 36, 58, 92))], -1)
    rgb *= (1 - .78 * seam)[..., None]
    Image.fromarray(rgb.clip(0, 255).astype("uint8")).save(OUT / "desk.png")
    rough = .46 - .05 * grain + .06 * cloud + .10 * dark + .07 * fine - .10 * arm + .20 * worn + .22 * scratch + .4 * seam
    Image.fromarray((rough.clip(.2, .95) * 255).astype("uint8")).save(OUT / "desk_rough.png")
    height = .62 + .05 * bump + .035 * grain - .05 * dark + .02 * cloud - .5 * seam - .16 * scratch - .28 * pit - .10 * worn
    Image.fromarray((height.clip(0, 1) * 65535).astype("uint16")).save(OUT / "desk_height.png")


def bird(size):
    im = Image.open(ART / "crime.jpg").convert("L"); w, h = im.size
    im = im.crop((int(.462 * w), int(.6565 * h), int(.538 * w), int(.7285 * h))).resize((int(size * .076 * w / (.072 * h)), size), Image.LANCZOS)
    return im.point(lambda v: 255 - v)


def oval(size):
    im = Image.new("RGBA", (int(size * .66) * 2, size * 2)); d = ImageDraw.Draw(im); w, h = im.size
    d.ellipse([0, 0, w - 1, h - 1], fill=(20, 18, 18, 255)); d.ellipse([5, 5, w - 6, h - 6], fill=(226, 84, 34, 255))
    d.ellipse([w * .27, h * .22, w * .73, h * .86], fill=(250, 248, 244, 255))
    b = bird(int(h * .80)); im.paste((16, 15, 15, 255), ((w - b.width) // 2, int(h * .10)), b)
    return im.resize((w // 2, h // 2), Image.LANCZOS)


def spaced(d, x, y, s, f, fill, track, anchor="m"):
    total = sum(d.textlength(c, font=f) + track for c in s) - track
    x = x - total / 2 if anchor == "m" else x
    for c in s:
        d.text((x, y), c, fill=fill, font=f, anchor="lm"); x += d.textlength(c, font=f) + track
    return total


BAND = (.652, .7325)


def crime():
    _, w, h, t = READING
    H = 1600; W = int(H * w / h); navy, white, rust = (10, 20, 30), (243, 243, 240), (196, 92, 48)
    im = ImageOps.fit(Image.open(ART / "crime.jpg").convert("RGB"), (W, H), Image.LANCZOS)
    im = im.filter(ImageFilter.UnsharpMask(3, 70, 2)); a = np.asarray(im, float) + gaussian_filter(rng.normal(size=(H, W)), .8)[..., None] * 9
    im = Image.fromarray(a.clip(0, 255).astype("uint8")); d = ImageDraw.Draw(im)
    d.rectangle([0, BAND[1] * H, W, H], fill=navy); d.rectangle([0, BAND[0] * H, W, BAND[1] * H], fill=white)
    f = lambda k, i=0: font("Futura.ttc", int(k * H), i)
    for s, x in (("PENGUIN", .28), ("CLASSICS", .735)): spaced(d, x * W, .693 * H, s, f(.0145), rust, .0135 * H)
    o = oval(int(.074 * H)); im.paste(o, ((W - o.width) // 2, int(.656 * H)), o)
    spaced(d, W / 2, .8135 * H, "FYODOR DOSTOYEVSKY", f(.026, 2), white, .0035 * H); d.line([(.2 * W, .853 * H), (.815 * W, .853 * H)], fill=rust, width=2)
    spaced(d, W / 2, .8965 * H, "CRIME AND PUNISHMENT", f(.024), white, .0035 * H)
    im.save(OUT / "cover_crime.png")
    W, H = 2400, int(2400 * t / h)
    sp = Image.fromarray(paper(W, H, navy, 1.2).astype("uint8")); d = ImageDraw.Draw(sp)
    spaced(d, .135 * W, .32 * H, "FYODOR DOSTOYEVSKY", font("Futura.ttc", int(.150 * H), 2), white, .015 * H, "l")
    d.line([(.125 * W, .52 * H), (.492 * W, .52 * H)], fill=rust, width=3)
    spaced(d, .135 * W, .72 * H, "CRIME AND PUNISHMENT", font("Futura.ttc", int(.142 * H)), white, .013 * H, "l")
    d.rectangle([BAND[0] * W, 0, BAND[1] * W, H], fill=white); o = oval(int(.076 * W)).rotate(90, expand=True); sp.paste(o, (int(sum(BAND) / 2 * W - o.width / 2), (H - o.height) // 2), o)
    spaced(d, .860 * W, .5 * H, "PENGUIN CLASSICS", font("Futura.ttc", int(.082 * H)), (170, 172, 176), .022 * H)
    sp.save(OUT / "spine_crime.png")


def envelope():
    W, H = 800, 1600
    red = paper(W, H, (92, 2, 4), 1.4)
    m = Image.new("L", (W, H)); d = ImageDraw.Draw(m)
    def lantern(x, y, r):
        d.ellipse([x - r, y - r * .92, x + r, y + r * .92], fill=255)
        for k in (.33, .68): d.ellipse([x - r * k, y - r * .92, x + r * k, y + r * .92], outline=90, width=5)
        d.ellipse([x - r * .40, y - r * .40, x + r * .40, y + r * .40], fill=255, outline=80, width=5)
        d.text((x, y), "\u798f", font=font("Songti.ttc", int(r * .62)), fill=70, anchor="mm")
        d.rectangle([x - r * .32, y - r * 1.06, x + r * .32, y - r * .88], fill=255); d.rectangle([x - r * .32, y + r * .88, x + r * .32, y + r * 1.04], fill=255)
        for k in range(-3, 4): d.line([(x + k * r * .08, y + r * 1.04), (x + k * r * .09, y + r * 1.5)], fill=230, width=4)
    for x, y, r in ((655, 190, 118), (690, 460, 104), (420, 420, 100), (640, 710, 98)): lantern(x, y, r)
    q = np.random.default_rng(5)
    for x, y in ((130, 330), (210, 250), (250, 380), (320, 190), (330, 300), (180, 470), (430, 170), (90, 560), (400, 620), (250, 620), (500, 250)):
        s = q.uniform(26, 40)
        for a in np.arange(5) * 1.2566 + q.uniform(0, 1): d.ellipse([x + s * .62 * np.cos(a) - s * .42, y + s * .62 * np.sin(a) - s * .42, x + s * .62 * np.cos(a) + s * .42, y + s * .62 * np.sin(a) + s * .42], fill=235)
        d.ellipse([x - s * .2, y - s * .2, x + s * .2, y + s * .2], fill=60)
    for c, x, y in zip("\u5927\u5409\u5927\u5229", (230, 230, 560, 560), (930, 1270, 1090, 1400)): d.text((x, y), c, font=font("Songti.ttc", 330, 0), fill=255, anchor="mm")
    d.rectangle([22, 22, W - 22, H - 22], outline=0)
    a = np.asarray(m, float) / 255; soft = gaussian_filter(a, 5)
    gy, gx = np.gradient(soft); light = np.clip(.62 + (gy + gx) * -9 + .08 * gaussian_filter(rng.normal(size=(H, W)), 3) * 6, .15, 1.25)
    gold = np.stack([light * c for c in (232, 176, 82)], -1)
    shade = 1 - .35 * np.clip(gaussian_filter(np.roll(a, (7, 7), (0, 1)), 4) - a, 0, 1)
    out = red * shade[..., None]; out = out * (1 - a[..., None]) + gold * a[..., None]
    Image.fromarray(out.clip(0, 255).astype("uint8")).save(OUT / "envelope.png")


def sketchbook():
    im = Image.open(ART / "sketchbook.jpg").convert("RGB"); k = im.width / 2212
    im = quad(im, [(x * k, y * k) for x, y in ((622, 332), (1797, 96), (1752, 1512), (611, 1190))], (1800, 1391))
    a = np.asarray(im, float)
    level = gaussian_filter(a.mean(-1), 260); a = a * (.35 + .65 * level.mean() / level)[..., None]
    Image.fromarray(a.clip(0, 255).astype("uint8")).save(OUT / "sketchbook.png")


def energel():
    k, z0 = 24, 15.7; W, H = int(122 * k), 816; mid = H // 2; X = lambda z: int((z - z0) * k)
    for ink, (deep, pale) in {"black": ((34, 24, 22), (112, 84, 74)), "blue": ((12, 24, 78), (52, 84, 170)), "red": ((82, 8, 10), (186, 44, 42))}.items():
        im = Image.new("RGB", (W, H), (198, 201, 207)); d = ImageDraw.Draw(im)
        d.rectangle([0, 0, X(51.7), H], fill=(240, 237, 232))
        for x in range(-H, X(51.7) + H, 30): d.line([(x, 0), (x + H // 2, H)], fill=(219, 214, 207), width=7)
        d.rectangle([X(51.7), 0, W, H], fill=(198, 201, 207))
        for a, b in ((52, 53.6), (57.4, 58.7)): d.rectangle([X(a), 0, X(b), H], fill=(46, 46, 50))
        name = Image.new("RGBA", (330, 84)); ImageDraw.Draw(name).text((165, 42), "Pentel", font=font("Arial Bold.ttf", 78), fill=(40, 42, 50), anchor="mm")
        name = name.rotate(-90, expand=True); im.paste(name, (X(55.5) - name.width // 2, mid - name.height // 2), name)
        a, b, half = X(62.9), X(129.7), 150
        edge = [(a + (b - a) * t / 80, half * min(1, t / 26) ** .55) for t in range(81)]
        shape = Image.new("L", (W, H)); ImageDraw.Draw(shape).polygon([(x, mid - y) for x, y in edge] + [(x, mid + y) for x, y in reversed(edge)], fill=255)
        ramp = np.zeros((H, W, 3), np.float32); xs = np.clip((np.arange(W) - a) / (X(80) - a), 0, 1)[None, :, None]; ys = np.clip(np.abs(np.arange(H) - mid) / half, 0, 1)[:, None, None]
        ramp[:] = np.array(deep) + (np.array(pale) - np.array(deep)) * xs * (1 - .55 * ys ** 2); ramp[:, X(105):] *= .62
        im.paste(Image.fromarray(ramp.clip(0, 255).astype("uint8")), (0, 0), shape.filter(ImageFilter.GaussianBlur(1.2)))
        logo = Image.new("RGBA", (620, 190)); q = ImageDraw.Draw(logo); x = 30
        for part, size in (("ENER", 88), ("G", 122), ("EL", 88)):
            f = font("Arial Black.ttf", size); q.text((x, 136), part, font=f, fill=(226, 228, 232), anchor="ls"); x += f.getlength(part) - 3
        logo = logo.transform(logo.size, Image.AFFINE, (1, .22, -30, 0, 1, 0), Image.BICUBIC); logo = logo.crop(logo.getbbox()); logo = logo.resize((X(82.8) - X(67.6), int(logo.height * (X(82.8) - X(67.6)) / logo.width)), Image.LANCZOS)
        im.paste(logo, (X(67.6), mid - logo.height + 4), logo); d = ImageDraw.Draw(im)
        d.text((X(68), mid + 38), "Liquid Gel Ink", font=font("Arial.ttf", 56), fill=(222, 222, 224), anchor="lm")
        d.rectangle([X(129.7), 0, W, H], fill=(24, 22, 25))
        size = Image.new("RGBA", (120, 84)); ImageDraw.Draw(size).text((60, 42), "07", font=font("Arial Bold.ttf", 72), fill=(235, 235, 238), anchor="mm")
        size = size.rotate(-90, expand=True); im.paste(size, (X(134.4) - size.width // 2, mid - size.height // 2), size)
        im.transpose(Image.ROTATE_90).save(OUT / f"energel_{ink}.png")


def hichew():
    W, side, face = 2300, 310, 620
    photo = np.asarray(Image.open(ART / "hichew_pack.png").convert("RGB"), float) / 255

    def panel(corners, h, top, bottom):
        sq = [(0, 0), (1, 0), (1, 1), (0, 1)]; m, b = [], []
        for (x, y), (u, v) in zip(sq, corners):
            m += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]; b += [u, v]
        q = np.linalg.solve(np.array(m, float), b)
        v, u = np.mgrid[0:h, 0:W]; u = (u + .5) / W; v = (v + .5) / h; d = q[6] * u + q[7] * v + 1
        x = (q[0] * u + q[1] * v + q[2]) / d; y = (q[3] * u + q[4] * v + q[5]) / d + 4 * u * (1 - u) * (top * (1 - v) + bottom * v)
        a = np.stack([map_coordinates(photo[..., c], [y, x], order=3, mode="nearest") for c in range(3)], -1).clip(0, 1) ** 1.35
        wrap = np.clip((np.minimum(a[..., 0], a[..., 2]) - a[..., 1]) / .35, 0, 1)
        a[..., 0] *= 1 - .42 * wrap; a[..., 1] *= 1 - .30 * wrap; a[..., 2] *= 1 - .16 * wrap
        return Image.fromarray((a * 255).astype("uint8")).filter(ImageFilter.UnsharpMask(6, 60, 2))
    front = panel([(197.5, 212), (658, 409.5), (588, 521), (115.5, 307)], face, 0, 7)
    edge = panel([(115.5, 307), (587, 521), (584.5, 563), (123, 346)], side, 7, 1)
    im = Image.new("RGB", (W, face + 2 * side)); im.paste(edge.rotate(180), (0, 0)); im.paste(front, (0, side)); im.paste(edge, (0, side + face))
    im.save(OUT / "hichew.png")


def keys():
    S = 16000; x0, x1, y0, y1 = KEY_AREA
    im = Image.new("RGB", (round((x1 - x0) * S), round((y1 - y0) * S)), (13, 13, 14)); d = ImageDraw.Draw(im)
    white = (232, 232, 228)

    def face(size, weight=400, name="SFNS.ttf"):
        f = ImageFont.truetype("/System/Library/Fonts/" + name, size)
        if name == "SFNS.ttf":
            f.set_variation_by_axes([{b"Width": 100, b"Weight": weight, b"Optical Size": 28, b"GRAD": 400}.get(a["name"], a["default"]) for a in f.get_variation_axes()])
        return f
    small, letter, pair, mark = face(29), face(82), face(62), face(46, 400, "Apple Symbols.ttf")
    signs = {"command": "\u2318", "option": "\u2325", "control": "\u2303"}

    def icon(n, x, y):
        r = 17
        tri = lambda cx, s: d.polygon([(cx - s * 11, y - 15), (cx - s * 11, y + 15), (cx + s * 13, y)], fill=white)
        if n in (1, 2):
            c = 7 if n == 1 else 9
            d.ellipse((x - c, y - c, x + c, y + c), outline=white, width=4)
            for a in range(8):
                dx, dy = np.cos(a * np.pi / 4), np.sin(a * np.pi / 4)
                d.line((x + dx * (c + 6), y + dy * (c + 6), x + dx * (c + 7 + 3 * n), y + dy * (c + 7 + 3 * n)), fill=white, width=4)
        elif n == 3:
            for bx, by, w, h in ((-24, -17, 20, 14), (0, -17, 26, 20), (-24, 2, 20, 16), (0, 8, 26, 10)):
                d.rectangle((x + bx, y + by, x + bx + w, y + by + h), outline=white, width=3)
        elif n == 4:
            d.ellipse((x - 17, y - 18, x + 9, y + 8), outline=white, width=4); d.line((x + 6, y + 5, x + 18, y + 17), fill=white, width=5)
        elif n == 5:
            d.rounded_rectangle((x - 7, y - 20, x + 7, y + 5), 7, fill=white); d.arc((x - 14, y - 10, x + 14, y + 12), 0, 180, fill=white, width=4); d.line((x, y + 12, x, y + 20), fill=white, width=4)
        elif n == 6:
            d.ellipse((x - r, y - r, x + r, y + r), fill=white); d.ellipse((x - r + 11, y - r - 7, x + r + 11, y + r - 7), fill=(13, 13, 14))
        elif n in (7, 9):
            s = -1 if n == 7 else 1
            tri(x - 12, s); tri(x + 12, s)
        elif n == 8:
            tri(x - 12, 1); d.rectangle((x + 8, y - 14, x + 13, y + 14), fill=white); d.rectangle((x + 19, y - 14, x + 24, y + 14), fill=white)
        else:
            d.polygon([(x - 22, y - 7), (x - 13, y - 7), (x - 2, y - 17), (x - 2, y + 17), (x - 13, y + 7), (x - 22, y + 7)], fill=white)
            for k in range(n - 10):
                d.arc((x - 14 - 9 * k, y - 10 - 9 * k, x + 10 + 9 * k, y + 10 + 9 * k), -45, 45, fill=white, width=4)
    for kx, ky, kw, kh, name, row, col in keycaps():
        l, r, t, b = ((kx - kw / 2 - x0) * S, (kx + kw / 2 - x0) * S, (y1 - ky - kh / 2) * S, (y1 - ky + kh / 2) * S)
        cx, cy = (l + r) / 2, (t + b) / 2; left = col < 7
        if row == 0 and name.startswith("F"):
            icon(int(name[1:]), cx, cy - 17); d.text((cx, b - 26), name, white, face(22), anchor="mm")
        elif name in ("left", "right", "up", "down"):
            dx, dy = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}[name]
            d.polygon([(cx + dx * 13, cy + dy * 13), (cx - dx * 9 - dy * 13, cy - dy * 9 - dx * 13), (cx - dx * 9 + dy * 13, cy - dy * 9 + dx * 13)], fill=white)
        elif name in signs:
            d.text((r - 26 if left else l + 26, t + 50), signs[name], white, mark, anchor="rm" if left else "lm")
            d.text((r - 24 if left else l + 24, b - 36), name, white, small, anchor="rm" if left else "lm")
        elif len(name) > 2 or name == "fn":
            d.text((l + 24 if left else r - 24, b - 36), name, white, small, anchor="lm" if left else "rm")
        elif len(name) == 2:
            d.text((cx, cy - 46), name[0], white, pair, anchor="mm"); d.text((cx, cy + 44), name[1], white, pair, anchor="mm")
        elif name:
            d.text((cx, cy), name, white, letter, anchor="mm")
    im.save(OUT / "keys.png")


def credit():
    im = Image.new("L", (2048, 310), 0); d = ImageDraw.Draw(im)
    for y, line in ((92, "ROANOKE BY JOE RAVI"), (222, "CC BY-SA 3.0 \u00b7 REGRADED")):
        f = font("Copperplate.ttc", 104, 1)
        wide = sum(f.getlength(ch) + 14 for ch in line) - 14; x = 1960 - wide
        for ch in line:
            d.text((x, y), ch, fill=255, font=f, anchor="lm"); x += f.getlength(ch) + 14
        print("credit", line, round(wide))
    im.filter(ImageFilter.GaussianBlur(1.2)).save(OUT / "credit.png")


def cover():
    W, H = 2240, 1600
    yy, xx = np.mgrid[:H, :W]
    cloud = lambda s: (lambda n: n / n.std())(gaussian_filter(rng.normal(size=(H, W)), s))
    left, right = 887, 1297
    wear = np.clip(.42 + .17 * cloud(70) + .10 * cloud(22) + .05 * cloud(5) + .03 * cloud(1.2), 0, 1)
    rim = np.minimum(np.minimum(xx, W - xx), np.minimum(yy, H - yy))
    wear = np.clip(wear + .40 * np.exp(-rim / 38.) + .12 * np.exp(-rim / 130.), 0, 1.25)
    for a, b in ((left, -1), (right, 1)):
        wear += .45 * np.exp(-np.abs(xx - a) / 7.) * ((xx - a) * b >= 0)
    marks = Image.new("L", (W, H)); pen = ImageDraw.Draw(marks)
    for _ in range(150):
        x, y, a, n = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(0, 6.3), int(rng.integers(12, 70)); bend = rng.normal() * .02
        spots = []
        for _ in range(n):
            spots.append((x, y)); x += 3 * np.cos(a); y += 3 * np.sin(a); a += bend
        pen.line(spots, fill=int(rng.integers(50, 170)), width=2)
    wear += np.asarray(marks.filter(ImageFilter.GaussianBlur(1.1)), float) / 255 * .5
    skin = np.array([36, 21, 18]) + np.clip(wear, 0, 1.3)[..., None] * np.array([48, 32, 27])
    nap = np.clip(1 + .055 * cloud(1.1) + .045 * cloud(3) + .03 * cloud(60), .6, 1.3)[..., None]
    suede = np.array([190, 122, 44]) * nap
    inside = ((xx > left) & (xx < right))[..., None]
    out = np.where(inside, suede, skin)
    Image.fromarray(out.clip(0, 255).astype("uint8")).save(OUT / "cover.png")


def eggs():
    S = 1000
    for n, size, lines in ((1, 132, ("easter egg #1:", "thanks for", "checking out", "the site")), (2, 112, ("easter egg #2:", "you're locked", "in if you", "found this"))):
        out = paper(S, S, (250, 222, 104), 2.2)
        f = ImageFont.truetype(str(OUT / "ph" / "NothingYouCouldDo.ttf"), size)
        ink = write(Image.new("L", (S, S)), [(t, 90, y) for t, y in zip(lines, (120, 360, 540, 720))], f, 5, .04, 2.2, .95)
        ink = np.clip(gaussian_filter(wobble(ink, 1.5, 14), .7) * 1.6, 0, 1)
        out = out * (1 - ink[..., None]) + np.array([34, 32, 38]) * ink[..., None]
        Image.fromarray(out.clip(0, 255).astype("uint8")).save(OUT / f"egg{n}.png")
    Image.open(ART / "postcard.png").convert("RGB").save(OUT / "egg3.png")


for step in (journal, ripped, notes, goals, spines, photos, desk, crime, envelope, sketchbook, hichew, energel, keys, credit, cover, eggs):
    step()
