import json, math, random, sys
from pathlib import Path
import bmesh, bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, str(Path(__file__).parent))
from layout import BOOKS, READING, KEY_AREA, keycaps

random.seed(4)
TEX = None
MATS = {}
WALL_Y = 0.42
rad = math.radians


def lin(c):
    if isinstance(c, str):
        c = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)


def mat(name, color="#888888", rough=.6, metal=0., image=None, bump=None, emit=0., emit_color=None, coat=0., alpha_t=0., hook=None):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    i = p.inputs
    i["Base Color"].default_value = lin(color)
    i["Roughness"].default_value = rough
    i["Metallic"].default_value = metal
    i["Coat Weight"].default_value = coat
    i["Transmission Weight"].default_value = alpha_t
    if emit:
        i["Emission Color"].default_value = lin(emit_color or color)
        i["Emission Strength"].default_value = emit
    if image:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(TEX / image), check_existing=True)
        t.extension = "EXTEND"
        uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "src"
        nt.links.new(uv.outputs[0], t.inputs[0]); nt.links.new(t.outputs[0], i["Base Color"])
    if bump:
        scale, strength, dist = bump
        co = nt.nodes.new("ShaderNodeTexCoord"); n = nt.nodes.new("ShaderNodeTexNoise"); b = nt.nodes.new("ShaderNodeBump")
        n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = 6
        b.inputs["Strength"].default_value = strength; b.inputs["Distance"].default_value = dist
        nt.links.new(co.outputs["Object"], n.inputs["Vector"]); nt.links.new(n.outputs[0], b.inputs["Height"]); nt.links.new(b.outputs[0], i["Normal"])
    if hook:
        hook(nt, p)
    MATS[name] = m
    return m


def ramp(nt, src, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    el = r.color_ramp.elements
    while len(el) < len(stops):
        el.new(.5)
    for e, (pos, c) in zip(el, stops):
        e.position = pos; e.color = lin(c)
    nt.links.new(src, r.inputs[0])
    return r.outputs[0]


def wood(stops, along=(1.6, 34, 34), rough=.42, planks=0., mottled=.55):
    def hook(nt, p):
        N, L = nt.nodes.new, nt.links.new
        co = N("ShaderNodeTexCoord"); mp = N("ShaderNodeMapping"); mp.inputs["Scale"].default_value = along
        src = co.outputs["Object"]
        if planks:
            sep = N("ShaderNodeSeparateXYZ"); L(src, sep.inputs[0])
            fl = N("ShaderNodeMath"); fl.operation = "DIVIDE"; fl.inputs[1].default_value = planks; L(sep.outputs[1], fl.inputs[0])
            fi = N("ShaderNodeMath"); fi.operation = "FLOOR"; L(fl.outputs[0], fi.inputs[0])
            cb = N("ShaderNodeCombineXYZ"); mu = N("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = 7.31
            L(fi.outputs[0], mu.inputs[0]); L(mu.outputs[0], cb.inputs[0]); L(mu.outputs[0], cb.inputs[2])
            ad = N("ShaderNodeVectorMath"); L(src, ad.inputs[0]); L(cb.outputs[0], ad.inputs[1]); src = ad.outputs[0]
        L(src, mp.inputs[0])
        n1 = N("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 3; n1.inputs["Detail"].default_value = 9; n1.inputs["Roughness"].default_value = .66
        n1.inputs["Distortion"].default_value = .5; L(mp.outputs[0], n1.inputs["Vector"])
        n2 = N("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 4.5; n2.inputs["Detail"].default_value = 5; L(src, n2.inputs["Vector"])
        mx = N("ShaderNodeMix"); mx.inputs[0].default_value = 1 - mottled; L(n2.outputs[0], mx.inputs[2]); L(n1.outputs[0], mx.inputs[3])
        col = ramp(nt, mx.outputs[0], stops)
        if planks:
            fr = N("ShaderNodeMath"); fr.operation = "FRACT"; L(fl.outputs[0], fr.inputs[0])
            seam = ramp(nt, fr.outputs[0], [(0, "#2a1a12"), (.012, "#ffffff"), (.99, "#ffffff"), (1, "#2a1a12")])
            mm = N("ShaderNodeMix"); mm.data_type = "RGBA"; mm.blend_type = "MULTIPLY"; mm.inputs[0].default_value = .8
            L(col, mm.inputs[6]); L(seam, mm.inputs[7]); col = mm.outputs[2]
        L(col, p.inputs["Base Color"])
        b = N("ShaderNodeBump"); b.inputs["Strength"].default_value = .25; b.inputs["Distance"].default_value = .0006
        L(n1.outputs[0], b.inputs["Height"]); L(b.outputs[0], p.inputs["Normal"])
        p.inputs["Roughness"].default_value = rough
    return hook


def scan(name, metres, tint="#ffffff", mix=1., grey=0., turn=0, bump=.15, even=None):
    def hook(nt, p):
        N, L = nt.nodes.new, nt.links.new
        co = N("ShaderNodeTexCoord"); mp = N("ShaderNodeMapping"); L(co.outputs["Object"], mp.inputs[0])
        mp.inputs["Scale"].default_value = (1 / metres,) * 3; mp.inputs["Rotation"].default_value = (0, 0, rad(turn))
        def tex(kind, space):
            t = N("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(TEX / "ph" / f"{name}_{kind}.jpg"), check_existing=True)
            t.image.colorspace_settings.name = space; t.projection = "BOX"; t.projection_blend = .15; L(mp.outputs[0], t.inputs[0]); return t.outputs[0]
        c = tex("diff", "sRGB")
        if even:
            e = N("ShaderNodeMix"); e.data_type = "RGBA"; e.inputs[0].default_value = even[0]; e.inputs[7].default_value = lin(even[1]); L(c, e.inputs[6]); c = e.outputs[2]
        hs = N("ShaderNodeHueSaturation"); hs.inputs["Saturation"].default_value = 1 - grey; L(c, hs.inputs["Color"])
        mx = N("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = mix; mx.clamp_result = False
        mx.inputs[7].default_value = lin(tint); L(hs.outputs[0], mx.inputs[6]); L(mx.outputs[2], p.inputs["Base Color"])
        L(tex("rough", "Non-Color"), p.inputs["Roughness"])
        b = N("ShaderNodeBump"); b.inputs["Strength"].default_value = bump; b.inputs["Distance"].default_value = .0008; L(c, b.inputs["Height"]); L(b.outputs[0], p.inputs["Normal"])
    return hook


def mottle(a, b, scale=18):
    def hook(nt, p):
        co = nt.nodes.new("ShaderNodeTexCoord"); n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = 8
        nt.links.new(co.outputs["Object"], n.inputs["Vector"])
        nt.links.new(ramp(nt, n.outputs[0], [(.3, a), (.72, b)]), p.inputs["Base Color"])
    return hook


class Part:

    def __init__(self, name):
        self.name, self.bm, self.slots = name, bmesh.new(), []
        self.uv = self.bm.loops.layers.uv.new("src")

    def slot(self, m):
        if m not in self.slots:
            self.slots.append(m)
        return self.slots.index(m)

    def _finish(self, faces, m, smooth, mx):
        idx = self.slot(m)
        for f in faces:
            f.material_index = idx; f.smooth = smooth
        if mx is not None:
            bmesh.ops.transform(self.bm, matrix=mx, verts=list({v for f in faces for v in f.verts}))
        return faces

    def box(self, size, at=(0, 0, 0), m=None, bevel=.001, seg=2, rot=None, smooth=True):
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1)
        bmesh.ops.scale(t, vec=size, verts=t.verts)
        bmesh.ops.translate(t, vec=(0, 0, size[2] / 2), verts=t.verts)
        if bevel:
            bmesh.ops.bevel(t, geom=t.edges[:], offset=min(bevel, min(size) * .49), segments=seg, profile=.5, affect="EDGES")
        return self.merge(t, m, smooth, Matrix.Translation(at) @ (rot or Matrix()))

    def slab(self, w, d, h, r, at=(0, 0, 0), m=None, bevel=.001, rot=None, seg=8):
        pts = []
        for cx, cy, a0 in ((w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, 90), (-w / 2 + r, -d / 2 + r, 180), (w / 2 - r, -d / 2 + r, 270)):
            pts += [(cx + r * math.cos(rad(a0 + 90 * i / seg)), cy + r * math.sin(rad(a0 + 90 * i / seg))) for i in range(seg + 1)]
        return self.prism(pts, h, at, m, bevel, rot)

    def prism(self, pts, h, at=(0, 0, 0), m=None, bevel=0, rot=None, smooth=True):
        t = bmesh.new()
        f = t.faces.new([t.verts.new((x, y, 0)) for x, y in pts])
        if f.normal.z > 0 or f.calc_area() and (f.normal_update() or f.normal.z > 0):
            f.normal_flip()
        r = bmesh.ops.extrude_face_region(t, geom=[f])
        bmesh.ops.translate(t, vec=(0, 0, h), verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)])
        if bevel:
            es = [e for e in t.edges if len(e.link_faces) == 2 and any(len(q.verts) > 4 for q in e.link_faces)]
            bmesh.ops.bevel(t, geom=es, offset=bevel, segments=2, profile=.5, affect="EDGES")
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        return self.merge(t, m, smooth, Matrix.Translation(at) @ (rot or Matrix()))

    def merge(self, t, m, smooth, mx):
        uvl = t.loops.layers.uv.get("src")
        vmap = {v: self.bm.verts.new(mx @ v.co) for v in t.verts}
        idx, out = self.slot(m), []
        for f in t.faces:
            g = self.bm.faces.new([vmap[v] for v in f.verts])
            g.material_index = idx; g.smooth = smooth
            if uvl:
                for a, b in zip(g.loops, f.loops):
                    a[self.uv].uv = b[uvl].uv
            out.append(g)
        t.free()
        return out

    def lathe(self, profile, m, at=(0, 0, 0), seg=40, rot=None, smooth=True):
        t = bmesh.new()
        rings = []
        for r, z in profile:
            rings.append([t.verts.new((0, 0, z))] if r < 1e-6 else
                         [t.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
        for a, b in zip(rings, rings[1:]):
            for i in range(seg):
                j = (i + 1) % seg
                vs = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]
                vs = list(dict.fromkeys(vs))
                if len(vs) > 2:
                    t.faces.new(vs)
        return self.merge(t, m, smooth, Matrix.Translation(at) @ (rot or Matrix()))

    def cyl(self, r, h, m, at=(0, 0, 0), rot=None, seg=28, bevel=.0004, r2=None):
        r2 = r if r2 is None else r2
        b = min(bevel, h * .4, r * .4)
        return self.lathe([(0, 0), (r - b, 0), (r, b), (r2, h - b), (r2 - b, h), (0, h)], m, at, seg, rot)

    def tube(self, pts, r, m, seg=10):
        pts = [Vector(p) for p in pts]
        rs = r if isinstance(r, (list, tuple)) else [r] * len(pts)
        t = bmesh.new(); rings = []; up = Vector((0, 0, 1))
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            a = d.cross(up if abs(d.dot(up)) < .95 else Vector((1, 0, 0))).normalized(); b = d.cross(a)
            rings.append([t.verts.new(p + rs[i] * (a * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg))) for k in range(seg)])
        for a, b in zip(rings, rings[1:]):
            for k in range(seg):
                t.faces.new([a[k], a[(k + 1) % seg], b[(k + 1) % seg], b[k]])
        t.faces.new(rings[0]); t.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(t, faces=t.faces)
        return self.merge(t, m, True, Matrix())

    def sheet(self, fn, nu, nv, m, smooth=True):
        t = bmesh.new(); uvl = t.loops.layers.uv.new("src")
        g = [[t.verts.new(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
        for j in range(nv):
            for i in range(nu):
                f = t.faces.new([g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]])
                for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                    l[uvl].uv = (a / nu, b / nv)
        return self.merge(t, m, smooth, Matrix())

    def done(self, at=(0, 0, 0), yaw=0, pitch=0, density=1., topdown=False, tag=None):
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me); self.bm.free()
        for m in self.slots:
            me.materials.append(m)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.matrix_world = Matrix.Translation(at) @ Matrix.Rotation(rad(yaw), 4, "Z") @ Matrix.Rotation(rad(pitch), 4, "X")
        ob["density"] = density
        ob["topdown"] = topdown
        return ob


def room():
    p = Part("wall")
    plaster = mat("plaster", hook=scan("painted_plaster_wall", 1.6, "#fff0d2", grey=.7, bump=.5, even=(.62, "#aba3a0")))
    X0, X1, Z0, Z1 = -.98, 1.92, -.75, 1.55
    x0, x1, z0, z1 = WIN
    for a, b, c, d in ((X0, x0, Z0, Z1), (x1, X1, Z0, Z1), (x0, x1, Z0, z0), (x0, x1, z1, Z1)):
        p.sheet(lambda u, v: (a + (b - a) * u, WALL_Y, c + (d - c) * v), 1, 1, plaster, False)
    p.sheet(lambda u, v: (X0, -1.6 + (WALL_Y + 1.6) * u, Z0 + (Z1 - Z0) * v), 1, 1, plaster, False)
    p.done(density=.42)
    f = Part("floor")
    f.sheet(lambda u, v: (-.98 + 2.9 * u, -1.6 + (WALL_Y + 1.6) * v, -.74), 1, 1,
            mat("floor", rough=.5, hook=wood([(.3, "#1d120b"), (.7, "#3c2616")], planks=.12)), False)
    f.done(density=.2)
    d = Part("desk")
    def boards(nt, p, axes=((1 / 1.536, 0, 0), (0, 1 / .768, 1 / .768)), shift=(.5, .4)):
        N, L = nt.nodes.new, nt.links.new
        co = N("ShaderNodeTexCoord"); uv = N("ShaderNodeCombineXYZ")
        for k, axis in enumerate(axes):
            dot = N("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"; dot.inputs[1].default_value = axis
            add = N("ShaderNodeMath"); add.inputs[1].default_value = shift[k]; L(co.outputs["Object"], dot.inputs[0]); L(dot.outputs["Value"], add.inputs[0]); L(add.outputs[0], uv.inputs[k])
        def tex(name, space):
            t = N("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(TEX / name), check_existing=True); t.image.colorspace_settings.name = space
            t.interpolation = "Cubic"; L(uv.outputs[0], t.inputs[0]); return t.outputs[0]
        tone = N("ShaderNodeHueSaturation"); tone.inputs["Hue"].default_value = .522; tone.inputs["Saturation"].default_value = .74
        L(tex("desk.png", "sRGB"), tone.inputs["Color"]); L(tone.outputs[0], p.inputs["Base Color"]); L(tex("desk_rough.png", "Non-Color"), p.inputs["Roughness"])
        b = N("ShaderNodeBump"); b.inputs["Strength"].default_value = .9; b.inputs["Distance"].default_value = .0022; L(tex("desk_height.png", "Non-Color"), b.inputs["Height"]); L(b.outputs[0], p.inputs["Normal"])
        p.inputs["Specular IOR Level"].default_value = .42
    top = mat("desk", hook=boards)
    W, D, r = 1.219, .610, .012
    pts = []
    for cx, cy, a0 in ((W / 2 - r, D / 2 - r, 0), (-W / 2 + r, D / 2 - r, 90), (-W / 2 + r, -D / 2 + r, 180)):
        pts += [(cx + r * math.cos(rad(a0 + 90 * i / 6)), cy + r * math.sin(rad(a0 + 90 * i / 6))) for i in range(7)]
    for i in range(1, 120):
        x = -W / 2 + r + (W - 2 * r) * i / 120
        pts.append((x, -D / 2 + .0016 * max(0, noise.noise((x * 7, 3, 1))) + .0030 * max(0, noise.noise((x * 38, 9, 2)) - .25)))
    pts += [(W / 2 - r + r * math.cos(rad(270 + 90 * i / 6)), -D / 2 + r + r * math.sin(rad(270 + 90 * i / 6))) for i in range(7)]
    d.prism(pts, .032, (0, 0, -.032), top, .0022)
    upright = mat("desk_leg", hook=lambda nt, p: boards(nt, p, ((0, 0, 1 / 1.536), (1 / .768, 1 / .768, 0)), (.5, .13)))
    leg, x, y = .062, W / 2 - .062, D / 2 - .060
    for sx in (-1, 1):
        for sy in (-1, 1): d.box((leg, leg, .709), (sx * x, sy * y, -.740), upright, .003)
        d.box((.022, 2 * y - leg + .004, .078), (sx * x, 0, -.1095), top, .0015)
    for sy in (-1, 1): d.box((2 * x - leg + .004, .022, .078), (0, sy * y, -.1095), top, .0015)
    d.done((0, .076, 0), density=1.35)


WIN = (-.80, -.13, .125, .90)


def engraved(nt, p):
    base = p.inputs["Base Color"]; mask = base.links[0].from_socket; mask.node.image.colorspace_settings.name = "Non-Color"
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs["A"].default_value = lin("#e9e8e2"); mix.inputs["B"].default_value = lin("#b9b3a6")
    cut = nt.nodes.new("ShaderNodeBump"); cut.invert = True; cut.inputs["Strength"].default_value = 1; cut.inputs["Distance"].default_value = .0007
    nt.links.new(mask, mix.inputs["Factor"]); nt.links.new(mix.outputs["Result"], base)
    nt.links.new(mask, cut.inputs["Height"]); nt.links.new(cut.outputs[0], p.inputs["Normal"])


def window():
    x0, x1, z0, z1 = WIN
    p = Part("window")
    wood_ = mat("white_paint", "#e9e8e2", .38, bump=(55, .10, .0008))
    y = WALL_Y
    dep = .105
    w, h, cx = x1 - x0, z1 - z0, (x0 + x1) / 2
    for x in (x0 + .009, x1 - .009): p.box((.018, dep, h), (x, y + dep / 2, z0), wood_, .001)
    for z in (z0, z1 - .018): p.box((w, dep, .018), (cx, y + dep / 2, z), wood_, .001)
    for x in (x0 - .022, x1 + .022): p.box((.052, .018, h + .06), (x, y - .008, z0 - .01), wood_, .003)
    p.box((w + .15, .018, .055), (cx, y - .008, z1), wood_, .003)
    p.box((w + .17, .050, .020), (cx, y - .018, z0 - .020), wood_, .005)
    p.box((w + .10, .014, .040), (cx, y - .006, z0 - .060), wood_, .003)
    yf, rail = y + .062, .034
    for s0, s1 in ((x0 + .018, cx - .001), (cx + .001, x1 - .018)):
        for x in (s0 + rail / 2, s1 - rail / 2): p.box((rail, .030, h - .036), (x, yf, z0 + .018), wood_, .004)
        for z, t in ((z0 + .018, .044), (z0 + .018 + (h - .036) * .66, .020), (z1 - .018 - rail, rail)): p.box((s1 - s0 - 2 * rail + .002, .028, t), ((s0 + s1) / 2, yf, z), wood_, .003)
    brass = mat("brass", "#b98a45", .28, 1., bump=(60, .05, .0004))
    p.box((.018, .007, .058), (cx, yf - .018, z0 + .30), brass, .003)
    p.box((.011, .014, .052), (cx, yf - .027, z0 + .262), brass, .004)
    p.done(density=1.0)

    s0, s1 = cx + .001 + rail, x1 - .018 - rail
    e = Part("credit")
    face, crown = yf - .0143, z0 + .0623
    rim = [(face, z0 + .0175), (face, crown - .003)] + [(face + .003 - .003 * math.cos(rad(a)), crown - .003 + .003 * math.sin(rad(a))) for a in (22.5, 45, 67.5, 90)] + [(yf + .006, crown)]
    for f in e.sheet(lambda u, v: (s0 - .001 + (s1 - s0 + .002) * u, *rim[round(v * 6)]), 1, 6, mat("credit", "#e9e8e2", .38, image="credit.png", hook=engraved)):
        for l in f.loops:
            c = l.vert.co; l[e.uv].uv = ((c.x - s0 - .002) / (s1 - s0 - .004), (c.z - z0 - .0205) / .039)
    e.done(density=5)

    c = Part("curtain")
    cloth = mat("curtain", hook=scan("rough_linen", .27, "#fff6e2", grey=.92, bump=.6))
    for a, b, folds, ph in ((-.955, -.765, 5.5, .3), (-.165, -.055, 3.5, 1.1)):
        def f(u, v):
            t = 2 * math.pi * folds * u + ph + .5 * math.sin(v * 2.3 + u * 5)
            amp = .017 * (1 - .25 * v) * (1 + .35 * math.sin(7 * u + ph))
            sag = .012 * math.sin(v * 3 + 9 * u)
            return (a + (b - a) * u + .004 * math.sin(2 * t) + sag * (1 - v), WALL_Y - .084 + amp * math.sin(t), .015 + 1.02 * v)
        c.sheet(f, 90, 10, cloth)
    c.tube([(-.99, WALL_Y - .084, 1.03), (.02, WALL_Y - .084, 1.03)], .008, mat("brass"), 10)
    c.done(density=.9)

    o = Part("city")
    cw = 1.34; ch = cw * .75; mx, mz, yy = CITY
    faces = o.sheet(lambda u, v: (mx + (u * 1.4 - .7) * cw, yy, mz + (v * 1.5 - .5) * ch), 1, 1, mat("city", "#000000", 1, image="city.png", hook=glow_image), False)
    for l in faces[0].loops:
        a, b = l[o.uv].uv; l[o.uv].uv = (a * 1.4 - .2, b * 1.5)
    o.done(density=.01)
    g = Part("glass")
    g.sheet(lambda u, v: (x0 + .018 + (w - .036) * u, yf + .006, z0 + .018 + (h - .036) * v), 1, 1, mat("glass_pane", "#ffffff"), False)
    g.done(density=.01).hide_render = True


CITY = (-.62, .444, 1.15)


def glow_image(nt, p):
    nt.links.new(p.inputs["Base Color"].links[0].from_socket, p.inputs["Emission Color"])
    nt.links.remove(p.inputs["Base Color"].links[0]); p.inputs["Emission Strength"].default_value = .8
    next(n for n in nt.nodes if n.type == "TEX_IMAGE").extension = "MIRROR"


def hull(points):
    pts = sorted(set(points))
    def side(seq):
        out = []
        for q in seq:
            while len(out) > 1 and (out[-1][0] - out[-2][0]) * (q[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (q[0] - out[-2][0]) <= 1e-12: out.pop()
            out.append(q)
        return out[:-1]
    return side(pts) + side(pts[::-1])


def lamp():
    p = Part("lamp")
    paint = mat("lamp_paint", "#ddd9cd", .34, coat=.3); inner = mat("shade_inner", "#fff3dc", .7, emit=.55, emit_color="#ffd9a0")
    steel = mat("lamp_steel", "#8f8d88", .3, 1.); dark = mat("lamp_dark", "#1c1b1a", .5)
    upright = Matrix.Rotation(rad(90), 4, "X")
    at = lambda q, y=0: Vector((q[0], y, q[1]))
    along = lambda a, b, k: (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)

    def plate(pivots, r, y, thick=.0034):
        ring = [(round(x + r * math.cos(k * math.tau / 28), 7), round(z + r * math.sin(k * math.tau / 28), 7)) for x, z in pivots for k in range(28)]
        p.prism(hull(ring), thick, (0, y + thick / 2, 0), paint, .0006, upright)

    def pair(a, b, r=.0062, y=.0100):
        for k in (-y, y): plate((a, b), r, k)

    def web(a, b, r=.0062, y=.0100):
        d = Vector((b[0] - a[0], 0, b[1] - a[1])); turn = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        p.box((.0030, 2 * y, d.length * .72), at(along(a, b, .14)), paint, .0006, rot=turn)

    def bolt(q, half=.0165):
        p.cyl(.0024, 2 * half, steel, at(q, half), upright, 14)
        for y in (-half, half + .0024): p.cyl(.0043, .0024, steel, at(q, y), upright, 20, .0006)

    def spring(a, b, y, r=.0042, turns=13):
        a, b = at(a, y), at(b, y); d = (b - a).normalized(); n = Vector((-d.z, 0, d.x)); s_ = Vector((0, 1, 0)); k = turns * 12
        p.tube([a, a.lerp(b, .08)], .0009, steel, 6); p.tube([a.lerp(b, .92), b], .0009, steel, 6)
        p.tube([a.lerp(b, .08 + .84 * i / k) + (n * math.cos(i * math.tau / 12) + s_ * math.sin(i * math.tau / 12)) * r for i in range(k + 1)], .0010, steel, 6)

    p.lathe([(0, 0), (.077, 0), (.0795, .002), (.0800, .004), (.0800, .0105), (.0785, .0128), (.0745, .0136), (.0725, .0150), (.0690, .0190), (.0600, .0222), (.0400, .0242), (.0235, .0250), (0, .0250)], paint, seg=80)
    p.lathe([(.0150, .0245), (.0150, .0285), (.0185, .0295), (.0212, .0325), (.0212, .0360), (.0185, .0390), (.0120, .0402), (.0080, .0405), (.0080, .0560), (0, .0560)], paint, seg=48)
    front, back = (.015, .062), (-.029, .055)
    lift, reach = (-.054, .102), (.078, .112)
    knee, heel = ((q[0] + lift[0], q[1] + lift[1]) for q in (front, back))
    low, high = (-.033, .188), (-.080, .204)
    chin, nape = ((q[0] + reach[0], q[1] + reach[1]) for q in (low, high))
    toe, neck = (.052, .084), (.061, .3275)

    for y in (-.0062, .0062): plate((front, back), .0078, y, .0030)
    p.box((.018, .010, .014), (0, 0, .050), paint, .002)
    pair(front, knee); pair(back, heel); web(back, heel)
    for y in (-.0140, .0140): plate((knee, heel, high, low), .0080, y)
    pair(low, chin); pair(high, nape); web(high, nape)
    for y in (-.0062, .0062): plate((chin, nape), .0074, y, .0030); plate((chin, neck), .0070, y, .0030)
    pair(front, toe, .0050, .0136); pair(knee, toe, .0050, .0172)
    for q in (front, back, chin, nape): bolt(q, .0128)
    for q in (low, high, heel): bolt(q, .0168)
    for q in (knee, toe): bolt(q, .0200)
    shin, thigh, calf = along(front, knee, .52), along(low, chin, .30), along(high, nape, .20)
    for q in (shin, thigh, calf): bolt(q, .0128)
    for y in (-.0052, .0052): spring(toe, shin, y); spring(calf, thigh, y)

    M = Matrix.Translation(Vector((.082, 0, .352))) @ HEAD
    p.tube([at(neck), M @ Vector((.020, 0, .002))], .0066, paint, 20)
    bolt(neck, .0095)
    p.lathe([(0, -.036), (.0170, -.0355), (.0205, -.0335), (.0215, -.0300), (.0232, .0100), (.0250, .0160), (.0262, .0180), (.0262, .0215), (.0300, .0250), (.0400, .0315), (.0500, .0405), (.0590, .0520), (.0660, .0660), (.0710, .0810), (.0738, .0950), (.0752, .1010), (.0752, .1035), (.0738, .1045)], paint, seg=80, rot=M)
    p.lathe([(.0738, .1045), (.0728, .1020), (.0715, .0945), (.0686, .0812), (.0638, .0672), (.0570, .0538), (.0484, .0428), (.0388, .0340), (.0290, .0280), (0, .0270)], inner, seg=80, rot=M)
    for i in range(14):
        turn = Matrix.Rotation(i * math.tau / 14, 4, "Z") @ Matrix.Translation((.0222, 0, -.0225)) @ Matrix.Rotation(math.atan(.0017 / .040), 4, "Y")
        p.box((.0010, .0034, .0260), (0, 0, 0), dark, .0004, rot=M @ turn)
    p.lathe([(.0130, .0270), (.0130, .0420), (.0165, .0480), (.0225, .0560), (.0262, .0660), (.0262, .0740), (.0225, .0850), (.0160, .0920), (.0080, .0955), (0, .0962)], mat("bulb", "#ffe3b0", .5, emit=14, emit_color="#ffd796"), seg=36, rot=M)
    global BULB, BEAM
    place = Matrix.Translation(LAMP) @ Matrix.Rotation(rad(LAMP_YAW), 4, "Z")
    BULB, BEAM = place @ M @ Vector((0, 0, .100)), (place @ M).to_3x3() @ Vector((0, 0, 1))
    return p.done(LAMP, LAMP_YAW, density=1.5)


LAMP, LAMP_YAW = (-.515, .040, 0), -20
HEAD = Matrix.Rotation(rad(180 - 50), 4, "Y")
STACK = Vector((-.275, .235, 0))


def even(fn, n=240):
    pts = [Vector(fn(i / n)) for i in range(n + 1)]; run = [0]
    for a, b in zip(pts, pts[1:]): run.append(run[-1] + (b - a).length)
    def at(v):
        want = v * run[-1]; k = next((i for i in range(1, n + 1) if run[i] >= want - 1e-9), n)
        f = (want - run[k - 1]) / max(run[k] - run[k - 1], 1e-9)
        return pts[k - 1].lerp(pts[k], f)
    return at


def matte(nt, p):
    p.inputs["Roughness"].default_value = .85; p.inputs["Specular IOR Level"].default_value = .12
    ink = nt.nodes.new("ShaderNodeGamma"); ink.inputs["Gamma"].default_value = 1.5
    dim = nt.nodes.new("ShaderNodeVectorMath"); dim.operation = "SCALE"; dim.inputs["Scale"].default_value = .42
    base = p.inputs["Base Color"]; image = base.links[0].from_socket
    nt.links.new(image, ink.inputs["Color"]); nt.links.new(ink.outputs[0], dim.inputs[0]); nt.links.new(dim.outputs[0], base)


def volume(bid, w, h, t):
    p = Part(f"book_{bid}")
    cover = mat(f"cover_{bid}", rough=.38, image=f"cover_{bid}.png", hook=matte if bid == "crime" else None)
    spine = mat(f"spine_{bid}", rough=.4, image=f"spine_{bid}.png", hook=matte if bid == "crime" else None)
    page = mat("pages", "#e6d8b6", .9, bump=(700, .4, .0008))
    back = mat(f"back_{bid}", {"vinland": "#0b3a5c", "kingdom": "#7a1c14", "crime": "#10151d"}.get(bid, "#1a1614"), .45)
    hard = bid in ("vinland", "goggins")
    c = .0022 if hard else .0006
    o = .0028 if hard else .0
    p.box((h - 2 * o - .0004, w - o - .001, t - 2 * c), (0, -.0004, c), page, .0002, 1)
    p.box((h, w, c), (0, 0, 0), back, min(.0008, c / 3), 1)
    r = .0003 if bid == "crime" else min(.003, t * .16)

    def bow(v):
        a = v * math.pi - math.pi / 2; e = 24 if bid == "crime" else 5
        return (0, -w / 2 - r * abs(math.cos(a)) ** (2 / e), t / 2 + t / 2 * math.copysign(abs(math.sin(a)) ** (2 / e), math.sin(a)))
    ring = even(bow)
    p.sheet(lambda u, v: (-h / 2 + h * u, *ring(v)[1:]), 1, 18, spine)
    for f in p.sheet(lambda u, v: (-h / 2 + h * u, -w / 2 + w * v, t), 1, 1, cover, False):
        for l, uv in zip(f.loops, ((0, 1), (0, 0), (1, 0), (1, 1))):
            l[p.uv].uv = uv
    p.box((h, w - .0006, c * .96), (0, 0, t - c), back, 0, 1)
    return p


def books():
    z = 0
    for bid, w, h, t, yaw, dx in BOOKS:
        volume(bid, w, h, t).done(STACK + Vector((dx, 0, z)), yaw, density=1.9)
        z += t + .0004
    bid, w, h, t = READING
    p = volume(bid, w, h, t); L, wide = .160, .080
    red = mat("envelope", rough=.7, image="envelope.png"); plain = mat("envelope_back", "#b01016", .55)
    M = Matrix.Translation((-h / 2 - .030, .004, t * .56)) @ Matrix.Rotation(rad(-.8), 4, "Z") @ Matrix.Rotation(rad(-1.5), 4, "Y")
    p.sheet(lambda u, v: M @ Vector((L * (1 - v), (u - .5) * wide, .0007)), 1, 1, red, False)
    p.box((L, wide, .0012), M @ Vector((L / 2, 0, -.0006)), plain, .0002, 1, rot=M.to_3x3().to_4x4())
    p.done((-.300, -.073, .0002), -70, density=3.4)


def scanned(p, name, mx, skip=(), only=None, ratio=1., centre=False):
    folder = TEX / "ph" / name
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(folder / f"{name}.gltf"))
    new = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    for o in new:
        if o.type != "MESH" or any(k in o.name for k in skip) or (only and o.name.split(".")[0] not in only): continue
        amount = ratio(o.name) if callable(ratio) else ratio
        if amount < 1: o.modifiers.new("d", "DECIMATE").ratio = amount
        bpy.context.view_layer.update()
        me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
        world = o.matrix_world.copy()
        if centre: world.translation = (0, 0, 0)
        for slot, m in enumerate(o.data.materials):
            if any(k in m.name for k in skip): continue
            nt = m.node_tree; uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "src"
            for n in nt.nodes:
                if n.type == "TEX_IMAGE": nt.links.new(uv.outputs[0], n.inputs[0])
                if n.type == "NORMAL_MAP": n.uv_map = "src"
            t = bmesh.new(); t.from_mesh(me)
            bmesh.ops.delete(t, geom=[f for f in t.faces if f.material_index != slot], context="FACES")
            old = t.loops.layers.uv[0]; lay = t.loops.layers.uv.new("src")
            for f in t.faces:
                for l in f.loops: l[lay].uv = l[old].uv
            p.merge(t, m, True, mx @ world)
    for n in [o.name for o in new]: bpy.data.objects.remove(bpy.data.objects[n])


def plant():
    folder = TEX / "ph"
    p = Part("plant")
    scanned(p, "potted_plant_02", Matrix.Scale(.53, 4), skip=("leaves",), ratio=lambda n: .10 if "dirt" in n else 1)

    def leafy(nt, pr):
        N, L = nt.nodes.new, nt.links.new
        uv = N("ShaderNodeUVMap"); uv.uv_map = "src"
        def tex(kind, space):
            t = N("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(folder / "anthurium_botany_01" / "textures" / f"anthurium_botany_01_{kind}_1k.jpg"), check_existing=True)
            t.image.colorspace_settings.name = space; L(uv.outputs[0], t.inputs[0]); return t.outputs[0]
        hs = N("ShaderNodeHueSaturation"); hs.inputs["Hue"].default_value = .505; hs.inputs["Saturation"].default_value = 1.12; hs.inputs["Value"].default_value = 1.9
        L(tex("diff", "sRGB"), hs.inputs["Color"]); L(hs.outputs[0], pr.inputs["Base Color"])
        nm = N("ShaderNodeNormalMap"); nm.uv_map = "src"; nm.inputs["Strength"].default_value = 1.6; L(tex("nor_gl", "Non-Color"), nm.inputs["Color"]); L(nm.outputs[0], pr.inputs["Normal"])
    leaf = mat("lily_leaf", rough=.34, hook=leafy)
    stem = mat("lily_stem", "#6f9440", .5); white = mat("spathe", "#f3f1df", .55); cream = mat("spadix", "#e9dba6", .8, bump=(900, .9, .0012))
    rnd = random.Random(11); soil = .161
    wall = .160

    def arc(phi, e0, bend, length, n, start):
        d = Vector((math.cos(phi), math.sin(phi), 0)); pts = [Vector(start)]; dirs = []
        for i in range(n):
            e = rad(e0 - bend * ((i + .5) / n) ** 1.7)
            v = d * math.cos(e) + Vector((0, 0, math.sin(e)))
            dirs.append(v); pts.append(pts[-1] + v * length / n)
        dirs.append(dirs[-1])
        return pts, dirs, Vector((-d.y, d.x, 0))

    def tuck(v):
        x, y, z = v
        if y > wall - .05: y = wall - .05 + .05 * math.tanh((y - wall + .05) / .05)
        return Vector((x, y, z))

    def blade(phi, e0, bend, length, width, roll, which):
        r0 = rnd.uniform(.006, .034); start = (math.cos(phi) * r0, math.sin(phi) * r0, soil)
        n = 30; cut = 13
        pts, dirs, side = arc(phi, e0, bend, length, n, start)
        p.tube([tuck(q) for q in pts[:cut + 2]], [.0021 - .0009 * i / (cut + 1) for i in range(cut + 2)], stem, 7)
        u0, u1, base, belly, half = ((.125, .715, .889, .042, .125), (.545, .985, .160, .018, .095))[which]
        wob = rnd.uniform(0, 6.28); m = n - cut
        def at(i, s):
            t = i / m; q, d = pts[cut + i], dirs[cut + i]
            w = width * (math.sin(math.pi * min(1, t ** .78)) ** .80) * (1 - .25 * t) + .0006
            up = side.cross(d).normalized()
            if up.z < 0 and abs(up.z) > .2: up = -up
            a = rad(roll * t); sd = side * math.cos(a) + up * math.sin(a); nn = up * math.cos(a) - side * math.sin(a)
            lift = abs(s) * w * .42 * (1 - .55 * t) + .0026 * math.sin(t * 15 + wob + (2 if s > 0 else 0)) * s * s - .0014 * math.sin(abs(s) * math.pi) * (t < 1)
            return tuck(q + sd * s * w + nn * lift), nn, (u0 + (u1 - u0) * t, 1 - (base - belly * 4 * t * (1 - t) - half * s * math.sin(math.pi * min(1, max(0, t)) ** .85) ** .8))
        for flip in (1, -1):
            t = bmesh.new(); lay = t.loops.layers.uv.new("src"); K = 8
            g = [[at(i, j / K * 2 - 1) for j in range(K + 1)] for i in range(m + 1)]
            vs = [[t.verts.new(c + nn * .0004 * flip) for c, nn, _ in row] for row in g]
            for i in range(m):
                for j in range(K):
                    ids = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                    f = t.faces.new([vs[a][b] for a, b in ids])
                    for l, (a, b) in zip(f.loops, ids): l[lay].uv = g[a][b][2]
            t.normal_update()
            if sum((f.normal.dot(g[m // 2][K // 2][1]) for f in t.faces)) * flip < 0: bmesh.ops.reverse_faces(t, faces=t.faces[:])
            p.merge(t, leaf, True, Matrix())
    golden = 2.39996
    for i in range(27):
        a = i / 26
        blade(i * golden + rnd.uniform(-.25, .25), 84 - 26 * a + rnd.uniform(-4, 4), 58 + 72 * a + rnd.uniform(-10, 14), .285 - .085 * a + rnd.uniform(-.015, .02), .0255 + rnd.uniform(-.004, .004), rnd.uniform(-38, 38), i % 2)

    for phi, e0, bend, length, size, turn in ((-1.9, 86, 22, .285, 1.0, -12), (-.4, 80, 34, .235, .86, 28), (2.9, 78, 38, .245, .80, -34), (.9, 83, 26, .215, .74, 16)):
        pts, dirs, side = arc(phi, e0, bend, length, 14, (math.cos(phi) * .008, math.sin(phi) * .008, soil))
        pts = [tuck(q) for q in pts]; p.tube(pts, [.0021 - .0007 * i / 14 for i in range(15)], stem, 8)
        F = Matrix.Translation(pts[-1]) @ Matrix.Rotation(rad(turn), 4, "Z") @ Matrix.Rotation(rad(-9), 4, "X") @ Matrix.Rotation(rad(turn * .4), 4, "Y") @ Matrix.Scale(size, 4)
        def petal(i, s, off):
            t = i / 16; w = .0215 * math.sin(math.pi * min(1, (t * .985 + .015) ** .62)) ** .75 * (1 - .15 * t) + .0002
            return F @ Vector((s * w, .0065 - .010 * abs(s) ** 1.7 * math.sin(math.pi * min(1, t + .12)) + .010 * t * t + off, -.004 + .068 * t))
        for flip in (0, .0006):
            t = bmesh.new(); vs = [[t.verts.new(petal(i, j / 4 - 1, flip)) for j in range(9)] for i in range(17)]
            for i in range(16):
                for j in range(8): t.faces.new([vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]])
            t.normal_update(); out = F.to_3x3() @ Vector((0, -1 if not flip else 1, 0))
            if sum(f.normal.dot(out) for f in t.faces) < 0: bmesh.ops.reverse_faces(t, faces=t.faces[:])
            p.merge(t, white, True, Matrix())
        knob = [(0, .002)]
        for i in range(22): knob += [((.0034 + .0006 * (i % 2)) * min(1, (22 - i) / 5 + .25), .003 + i * .0015)]
        p.lathe(knob + [(0, .0365)], cream, seg=14, rot=F @ Matrix.Translation((0, -.0005, 0)) @ Matrix.Rotation(rad(5), 4, "X"))
    bmesh.ops.scale(p.bm, vec=(.87, .87, .87), verts=p.bm.verts)
    return p.done((-.508, .265, 0), 38, density=1.45)


def bookstand():
    p = Part("journal")
    walnut = mat("walnut", hook=scan("white_oak_veneer", .5, "#b08a68", turn=90))
    black = mat("blackmetal", "#100f0f", .3, .8)
    W, H = .345, .245
    p.slab(W, H, .010, .022, (0, H / 2, 0), walnut, .0018)
    p.box((.30, .012, .030), (0, -.002, 0), walnut, .002)
    for s in (-1, 1):
        p.cyl(.006, .006, black, (s * .135, -.002, .030))
        pts = [(s * .135, -.002, .037), (s * .10, .002, .037), (s * .085, .010, .036), (s * .05, .014, .0345), (s * .028, .014, .0335)]
        p.tube(pts, .0026, black, 8)
        p.box((.016, .009, .004), (s * .022, .014, .0305), black, .0015)
    pw, ph = .152, .203
    leather = mat("journal_cover", "#4a1f16", .55, bump=(260, .3, .0006))
    p.slab(2 * pw + .012, ph + .006, .003, .008, (0, .010 + ph / 2, .010), leather, .0008)
    edge = mat("page_edges", "#e4dac2", .95, bump=(900, .5, .0008))
    paper = mat("journal_page", rough=.93, image="journal.png")

    def lift(s):
        s = abs(s)
        return .0135 * (1 - math.exp(-s / .07)) * (1 - .30 * max(0, s - .4) ** 1.5) + .0008
    zb = .0132

    def top(u, v):
        s = (u - .5) * 2
        return (s * pw, .011 + ph * v, zb + lift(s))
    p.sheet(top, 48, 2, paper)
    for v in (0, 1):
        p.sheet(lambda u, w, v=v: ((u - .5) * 2 * pw * (1 if v == 0 else -1), .011 + ph * v, zb + (lift((u - .5) * 2)) * w), 48, 1, edge)
    for s in (-1, 1):
        p.sheet(lambda u, w, s=s: (s * pw, .011 + ph * (u if s > 0 else 1 - u), zb + lift(1) * w), 1, 1, edge)
    p.sheet(lambda u, v: (.004 * math.sin(v * 3) + (u - .5) * .006, .214 + .035 * v, .0145 + .010 * math.sin(v * 3.1)), 1, 8, mat("ribbon", "#6b2018", .6))
    lean = 47
    back = Matrix.Rotation(rad(-lean), 4, "X"); H0 = .025
    p.box((.305, .185, .010), back @ Vector((0, .058, -H0)), walnut, .003, rot=back)
    p.box((.11, .008, .146), back @ Vector((0, .145, .009 - H0)), walnut, .002, rot=back @ Matrix.Rotation(rad(10.6), 4, "X"))
    ob = p.done((.264, .150, H0), -18, lean, density=2.6)
    return ob


def macbook():
    grey = mat("spacegrey", "#8b8a8c", .34, .9)
    dark = mat("mac_key", "#0c0c0d", .55)
    p = Part("macbook")
    W, D = .3041, .2124
    t = bmesh.new()
    seg, r, pts = 8, .012, []
    for cx, cy, a0 in ((W / 2 - r, D / 2 - r, 0), (-W / 2 + r, D / 2 - r, 90), (-W / 2 + r, -D / 2 + r, 180), (W / 2 - r, -D / 2 + r, 270)):
        pts += [(cx + r * math.cos(rad(a0 + 90 * i / seg)), cy + r * math.sin(rad(a0 + 90 * i / seg))) for i in range(seg + 1)]
    faces = p.prism(pts, .011, (0, 0, .0012), grey, .0012)
    for v in {v for f in faces for v in f.verts}:
        if v.co.z > .006:
            v.co.z -= .0068 * (.5 - v.co.y / D)
    slope = math.atan(.0068 / D)
    def deck(y):
        return .0122 - .0068 * (.5 - y / D)
    R = Matrix.Rotation(slope, 4, "X")
    caps = mat("keycaps", rough=.55, image="keys.png")
    kx0, kx1, ky0, ky1 = KEY_AREA
    for kx, ky, kw, kh, *_ in keycaps():
        at = Vector((kx, ky, deck(ky) - .0001))
        p.box((kw, kh, .0009), at, dark, .0004, 1, rot=R)
        top = lambda u, v: at + R @ Vector(((u - .5) * (kw - .001), (v - .5) * (kh - .001), .00094))
        face = p.sheet(top, 1, 1, caps, False)
        for f in face:
            for l in f.loops:
                a, c = l[p.uv].uv
                l[p.uv].uv = ((kx + (a - .5) * (kw - .001) - kx0) / (kx1 - kx0), (ky + (c - .5) * (kh - .001) - ky0) / (ky1 - ky0))
    p.slab(.120, .078, .0003, .003, (0, -.060, deck(-.060) - .0001), mat("trackpad", "#7d7c7e", .3, .85), .0001, rot=R)
    p.tube([(-.125, .1045, .0112), (.125, .1045, .0112)], .0042, dark, 10)
    tilt = Matrix.Translation((0, .1035, .0125)) @ Matrix.Rotation(rad(LID), 4, "X")
    h = .2085
    p.slab(W, h, .0042, .011, (0, 0, 0), grey, .0010, rot=tilt @ Matrix.Translation((0, h / 2, -.0042)))
    p.slab(W - .003, h - .003, .0005, .0098, (0, 0, 0), mat("bezel", "#050505", .22), .0002, rot=tilt @ Matrix.Translation((0, h / 2, 0)))
    place = dict(at=MAC, yaw=-4)
    p.done(density=1.0, **place)
    s = Part("screen")
    sw, sh = .2957, .1959
    glow = mat("screen", "#000000", .3, emit=.55, emit_color="#efe2cc")
    M = tilt @ Matrix.Translation((0, h / 2 + .0021, .0009))
    s.sheet(lambda u, v: M @ Vector(((u - .5) * sw, (v - .5) * sh, 0)), 1, 1, glow, False)
    s.done(density=.05, **place)


LID = 73
MAC = (-.018, -.075, 0)


def energel(p, at, mx, ink="black", lift=0):
    chrome = mat("chrome", "#cfcac0", .2, 1.); black = mat("energel_plastic", "#151416", .25, coat=.4)
    skin = mat("energel_" + ink, rough=.3, image=f"energel_{ink}.png", coat=.35)
    M = Matrix.Translation(at) @ mx
    z0, z1, cap = .0157, .1377, .1297

    def barrel(u, v):
        z = z0 + (z1 - z0) * v; a = math.tau * (u - .25)
        r = .0050 + .0003 * min(1, (z - z0) / .004) + .0003 * max(0, (z - .06) / .07)
        if z > cap + .0005: r = .0062 - .0010 * max(0, (z - .1340) / .0037)
        return M @ Vector((r * math.cos(a), r * math.sin(a), z))
    p.sheet(barrel, 24, 61, skin)
    p.lathe([(0, 0), (.0004, .0002), (.0004, .0032), (.0011, .0036), (.0014, .0045), (.0030, .0098), (.0044, .0140), (.0050, z0)], chrome, seg=24, rot=M)
    p.lathe([(.0052, z1), (.0041, z1 + .0002), (.0041, .1418), (.0034, .1430), (0, .1432)], chrome, seg=24, rot=M)
    face = Matrix(((-1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    lay = lambda r: M @ Matrix.Translation((0, r, 0)) @ face
    p.prism([(-.0009, .0880), (.0009, .0880), (.0021, .1060), (.0027, .1308), (-.0027, .1308), (-.0021, .1060)], .0008, (0, 0, 0), chrome, .0003, lay(.0066 + lift))
    p.prism([(-.0018, .1168), (.0018, .1168), (.0021, .1300), (-.0021, .1300)], .0004, (0, 0, 0), black, .0001, lay(.0073 + lift))
    p.box((.0050, .0030 + lift, .0060), (0, 0, 0), black, .0006, 2, rot=M @ Matrix.Translation((0, .0060 + lift / 2, .1305)))


def clear(tint, haze=.1, rough=.08):
    def hook(nt, p):
        N, L = nt.nodes.new, nt.links.new
        thru, mx = N("ShaderNodeBsdfTransparent"), N("ShaderNodeMixShader"); thru.inputs[0].default_value = lin(tint)
        edge, fac = N("ShaderNodeLayerWeight"), N("ShaderNodeMath"); edge.inputs[0].default_value = .35
        fac.operation = "MULTIPLY_ADD"; fac.use_clamp = True; fac.inputs[1].default_value = .6; fac.inputs[2].default_value = haze
        p.inputs["Roughness"].default_value = rough
        end = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        L(edge.outputs["Facing"], fac.inputs[0]); L(fac.outputs[0], mx.inputs[0]); L(thru.outputs[0], mx.inputs[1]); L(p.outputs[0], mx.inputs[2]); L(mx.outputs[0], end.inputs[0])
    return hook


def clip(p, M, wide, thick, line, m):
    t = bmesh.new(); rings = []
    for y, z, k in line:
        w = wide * k / 2; r = min(thick * .45, w * .8)
        rings.append([t.verts.new((x, y + o, z)) for x, o in ((-w, 0), (w, 0), (w, thick - r), (w - r, thick), (-w + r, thick), (-w, thick - r))])
    for a, b in zip(rings, rings[1:]):
        for k in range(6): t.faces.new([a[k], a[(k + 1) % 6], b[(k + 1) % 6], b[k]])
    t.faces.new(rings[0]); t.faces.new(rings[-1]); bmesh.ops.recalc_face_normals(t, faces=t.faces)
    p.merge(t, m, True, M)


def bic(p, at, mx, color):
    shell = mat("bic_barrel", "#cfd0cc", hook=clear("#e9ebe8")); c = mat("bic_" + color, color, .22, coat=.5)
    M = Matrix.Translation(at) @ mx
    p.lathe([(.0045, .004), (.0045, .118)], shell, seg=6, rot=M, smooth=False)
    p.lathe([(0, .002), (.0040, .002), (.0045, .004)], c, seg=18, rot=M)
    p.lathe([(.0016, .006), (.0016, .118)], c, seg=12, rot=M)
    t = bmesh.new(); rings = []
    for r, z, rib in ((.0044, .1130, 0), (.0058, .1130, 0), (.0058, .1136, 0), (.0050, .1146, .2), (.0050, .1250, 1), (.0048, .1330, 1), (.0043, .1400, 1), (.0035, .1448, .7), (.0024, .1478, .1), (.0021, .1481, 0), (.0015, .1479, 0), (.0014, .1440, 0)):
        rings.append([t.verts.new(((r - rib * .00042 * (k % 4 == 2) + rib * .00012 * (k % 4 == 0)) * math.cos(math.tau * k / 48), (r - rib * .00042 * (k % 4 == 2) + rib * .00012 * (k % 4 == 0)) * math.sin(math.tau * k / 48), z)) for k in range(48)])
    for a, b in zip(rings, rings[1:]):
        for k in range(48): t.faces.new([a[k], a[(k + 1) % 48], b[(k + 1) % 48], b[k]])
    t.faces.new(rings[-1]); p.merge(t, c, True, M)
    clip(p, M, .0044, .0016, [(.0053, .0880, .35), (.0056, .0890, .72), (.0058, .0920, .9), (.0056, .1120, 1), (.0050, .1160, 1), (.0046, .1300, .9), (.0038, .1400, .7), (.0024, .1450, .5)], c)


def muji(p, at, mx, ink):
    shell = mat("muji_shell", "#f4f6f6", hook=clear("#f8fafb", .5, .6)); smoke = mat("muji_smoke", "#e6eaed", hook=clear("#f1f4f6", .46, .55)); c = mat("muji_ink", ink, .3)
    M = Matrix.Translation(at) @ mx
    p.lathe([(0, .002), (.0040, .002), (.0044, .004), (.0044, .1135)], shell, seg=28, rot=M)
    p.lathe([(.0015, .006), (.0015, .1120), (.0020, .1125), (.0020, .1280), (.0009, .1310), (.0004, .1345), (0, .1346)], c, seg=14, rot=M)
    p.lathe([(.0044, .1130), (.0049, .1130), (.0050, .1290)], shell, seg=28, rot=M)
    p.lathe([(.0050, .1290), (.0050, .1484), (.0047, .1490), (0, .1490)], smoke, seg=28, rot=M)
    p.lathe([(0, .1470), (.0034, .1470), (.0034, .1375), (.0019, .1370), (.0019, .1330)], c, seg=18, rot=M)
    p.box((.0036, .0032, .0030), (0, 0, 0), shell, .0005, 2, rot=M @ Matrix.Translation((0, .0062, .1458)))
    clip(p, M, .0036, .0012, [(.0064, .1090, .5), (.0066, .1100, .9), (.0068, .1130, 1), (.0068, .1484, 1), (.0068, .1488, .8)], shell)


def penholder():
    p = Part("pens")
    bamboo = mat("bamboo", hook=scan("bamboo_veneer", .34, "#dcb27c", turn=90, bump=.35))
    w, h, t = .080, .108, .0068
    def ring(half, r, z):
        out = []
        for k in range(4):
            c = [(half - r, -.0004)] + [((half - r) + r * math.sin(rad(9 * i)), r - r * math.cos(rad(9 * i))) for i in range(11)] + [(half, r + .0004)]
            for x, y in c:
                q = Matrix.Rotation(rad(90 * k), 2) @ Vector((x if y >= 0 else x - .0004, -half + max(y, 0)))
                out.append(t_.verts.new((q.x, q.y, z)))
        return out

    t_ = bmesh.new(); e, r = .0016, .0034; a, b = w / 2, w / 2 - t
    turn = [rad(15 * i) for i in range(7)]
    rows = [ring(a - e * (1 - math.sin(q)), r, e * (1 - math.cos(q))) for q in turn] + [ring(a, r, e + .0004), ring(a, r, h - e - .0004)]
    rows += [ring(a - e * (1 - math.cos(q)), r, h - e + e * math.sin(q)) for q in turn] + [ring(a - e - .0004, r, h), ring(b + e + .0004, .0012, h)]
    rows += [ring(b + e * (1 - math.sin(q)), .0012, h - e + e * math.cos(q)) for q in turn] + [ring(b, .0012, h - e - .0004), ring(b, .0012, .004)]
    for u, v in zip(rows, rows[1:]):
        for k in range(len(u)): t_.faces.new([u[k], u[(k + 1) % len(u)], v[(k + 1) % len(u)], v[k]])
    bmesh.ops.recalc_face_normals(t_, faces=t_.faces); p.merge(t_, bamboo, True, Matrix())
    p.box((w - 2 * t, w - 2 * t, .006), (0, 0, 0), bamboo, 0)

    def lean(ax, ay, spin):
        return Matrix.Rotation(rad(ax), 4, "Y") @ Matrix.Rotation(rad(ay), 4, "X") @ Matrix.Rotation(rad(spin), 4, "Z")
    energel(p, (.0142, -.0252, .018), lean(-2.8, -4, 170), "black"); energel(p, (.0039, -.0160, .018), lean(1.1, -9, 158), "blue")
    energel(p, (.0162, .0152, .018), lean(-6, -1.7, 143), "red")
    muji(p, (.0230, -.0105, .006), lean(.8, 7.6, 250), "#1b2030")
    bic(p, (-.0181, .0243, .006), lean(-4.8, -1.7, 169), "#e0559b"); bic(p, (-.0025, .0025, .006), lean(-3.2, -4.8, 152), "#5a2ca0")
    bic(p, (-.0070, -.0246, .006), lean(2.5, 2, 248), "#f26a1b"); bic(p, (.0167, .0028, .006), lean(6.2, -3.4, 184), "#3f9fdc")
    bic(p, (-.0066, .0127, .006), lean(-2.2, -7.2, 245), "#f2cf1f"); bic(p, (-.0143, -.0053, .006), lean(-6.3, -7.6, 219), "#3f9b35")
    p.done((-.535, -.135, 0), 24, density=1.5)


def np_range(a, b, step):
    n = max(1, round((b - a) / step))
    return [a + (b - a) * i / n for i in range(n)]


def pocket():
    p = Part("fieldnotes")
    hide = mat("hide", rough=.5, image="cover.png", bump=(190, .4, .0007))
    thread = mat("thread", "#a8763f", .8)
    W, H, R = .224, .160, .009

    def curve(x):
        return .0020 + .0022 * (abs(x) / (W / 2)) ** 3

    def reach(y):
        over = max(0, abs(y) - (H / 2 - R))
        return W / 2 - R + math.sqrt(max(0, R * R - over * over))

    def paint(faces, at=lambda c: (c.x / W + .5, c.y / H + .5)):
        for f in faces:
            for l in f.loops: l[p.uv].uv = at(l.vert.co)

    def layer(a, b, low, high, nu):
        def spot(u, v, w):
            y = H / 2 * math.sin(math.pi * (v - .5)); r = reach(y)
            x = max(a, -r) + (min(b, r) - max(a, -r)) * u
            return (x, y, curve(x) + low + (high - low) * w)
        paint(p.sheet(lambda u, v: spot(u, v, 1), nu, 20, hide))
        paint(p.sheet(lambda u, v: spot(1 - u, v, 0), nu, 20, hide))
        for v in (0, 1): paint(p.sheet(lambda u, w, v=v: spot(u if v == 0 else 1 - u, v, w), nu, 1, hide, False))
        for u in (0, 1): paint(p.sheet(lambda v, w, u=u: spot(u, v if u else 1 - v, w), 20, 1, hide, False))
    FOLD = (-.0233, .0177)
    layer(-W / 2, W / 2, -.0018, 0, 36)
    layer(-W / 2, FOLD[0], 0, .0014, 14); layer(FOLD[1], W / 2, 0, .0014, 14)
    inset = .0034; w, h, r = W / 2 - inset, H / 2 - inset, R - inset
    path = [(x, -h, 0) for x in np_range(-w + r, w - r, .0001)]
    path += [(w - r + r * math.sin(a), -h + r - r * math.cos(a), a) for a in np_range(0, math.pi / 2, .0001 / r)]
    path += [(w, y, math.pi / 2) for y in np_range(-h + r, h - r, .0001)]
    path += [(w - r + r * math.cos(a), h - r + r * math.sin(a), a + math.pi / 2) for a in np_range(0, math.pi / 2, .0001 / r)]
    path += [(-x, -y, a + math.pi) for x, y, a in path]
    for x, y, a in path[::47]:
        if FOLD[0] - .002 < x < FOLD[1] + .002: continue
        p.box((.0034, .0008, .0006), (x, y, curve(x) + .0012), thread, .0002, 1, rot=Matrix.Rotation(a, 4, "Z"))
    x0, x1, half = .108, .177, .014

    def strap(u, v, w):
        x = x0 + (x1 - x0) * math.sin(math.pi / 2 * u); over = max(0, x - (x1 - half))
        fall = max(0, 1 - (x - x0) / .03)
        return (x, (v - .5) * 2 * max(.0002, math.sqrt(max(0, half * half - over * over))), .0002 + .0003 * fall * fall * (3 - 2 * fall) + .0016 * w)
    suede = lambda c: (.488 + c.y / W, (c.x - .145) / H + .5)
    paint(p.sheet(lambda u, v: strap(u, v, 1), 30, 6, hide), suede)
    for v in (0, 1): paint(p.sheet(lambda u, w, v=v: strap(u if v == 0 else 1 - u, v, w), 30, 1, hide, False), suede)
    paint(p.sheet(lambda v, w: strap(1, v, w), 6, 1, hide, False), suede)
    brass = mat("snap", "#8c7440", .38, .9)
    p.lathe([(.0057, 0), (.0057, .0007), (.0051, .0012), (.0040, .0010), (.0034, .0010), (.0031, .0017), (.0021, .0017), (.0018, .0004), (0, .0004)], brass, (.1625, 0, .0018), 32)
    kraft = mat("kraft", "#a47c4c", .9, bump=(400, .3, .0004))
    nw, nh = .0885, .139
    p.slab(2 * nw, nh, .0010, .004, (0, 0, .0052), kraft, .0002)
    page = mat("notes_page", rough=.94, image="notes.png")

    def lift(s):
        return .0052 * (1 - math.exp(-abs(s) / .10)) + .0002
    p.sheet(lambda u, v: ((u - .5) * 2 * nw * .985, (v - .5) * nh * .985, .0062 + lift((u - .5) * 2)), 36, 2, page)
    edge = mat("page_edges")
    for v in (0, 1):
        p.sheet(lambda u, w, v=v: ((u - .5) * 2 * nw * .985 * (1 if v == 0 else -1), (v - .5) * nh * .985, .0062 + lift((u - .5) * 2) * w), 36, 1, edge)
    for s in (-1, 1):
        p.sheet(lambda u, w, s=s: (s * nw * .985, (u - .5) * nh * .985 * s, .0062 + lift(1) * w), 1, 1, edge)
    lx, lz, y0, y1 = .1012, curve(.1012) + .0014 + .0062, .0350, .0575

    def loop(u, v, r):
        a = math.pi * min(1, max(0, (u - .18) / .64)); drop = max(0, .18 - u, u - .82) / .18
        return (lx + r * math.cos(a), y0 + (y1 - y0) * v, lz + r * math.sin(a) - .0056 * drop)
    paint(p.sheet(lambda u, v: loop(1 - u, v, .0069), 50, 2, hide)); paint(p.sheet(lambda u, v: loop(u, v, .0061), 50, 2, hide))
    for v in (0, 1): paint(p.sheet(lambda u, w, v=v: loop(1 - u if v == 0 else u, v, .0061 + .0008 * w), 50, 1, hide, False))
    energel(p, (lx, -.068, lz), Matrix.Rotation(rad(-90), 4, "X") @ Matrix.Rotation(rad(180), 4, "Z"), "black", .0011)
    p.done((.268, -.122, 0), -9, density=2.4)


def knurled(nt, p):
    N, L = nt.nodes.new, nt.links.new
    def calc(op, a, b=None):
        n = N("ShaderNodeMath"); n.operation = op
        for k, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[k].default_value = v
            else: L(v, n.inputs[k])
        return n.outputs[0]
    split = N("ShaderNodeSeparateXYZ"); L(N("ShaderNodeTexCoord").outputs["Object"], split.inputs[0])
    x, y, z = split.outputs
    turn, run = calc("MULTIPLY", calc("ARCTAN2", y, calc("SUBTRACT", z, .0053)), 17), calc("MULTIPLY", x, 3900)
    ridges = calc("MULTIPLY", calc("ABSOLUTE", calc("SINE", calc("ADD", turn, run))), calc("ABSOLUTE", calc("SINE", calc("SUBTRACT", turn, run))))
    b = N("ShaderNodeBump"); b.inputs["Strength"].default_value = 1; b.inputs["Distance"].default_value = .00035
    L(ridges, b.inputs["Height"]); L(b.outputs[0], p.inputs["Normal"])


def rotring():
    p = Part("rotring")
    paint = mat("rotring_red", "#4a1719", .36, .35); knurl = mat("knurl", "#451517", .38, .4, hook=knurled)
    steel = mat("chrome"); red = mat("rot_red", "#d2261c", .4)
    axis, flat = .0053, .0045
    M = Matrix.Translation((0, 0, axis)) @ Matrix.Rotation(rad(90), 4, "Y")
    p.lathe([(0, -.0710), (.0005, -.0708), (.0007, -.0690), (.0015, -.0655), (.0015, -.0650)], steel, seg=24, rot=M)
    p.lathe([(.0015, -.0652), (.0020, -.0650), (.0022, -.0645), (.0022, -.0570), (.0040, -.0545), (.0044, -.0540), (.0044, -.0530)], paint, seg=40, rot=M)
    p.lathe([(.0044, -.0530), (.0044, -.0180)], knurl, seg=48, rot=M)
    corner = flat / math.cos(rad(30))
    hexagon = [(corner * math.cos(rad(30 + 60 * k + d)), corner * math.sin(rad(30 + 60 * k + d))) for k in range(6) for d in (-3, 3)]
    p.prism(hexagon, .0600, (0, 0, axis), paint, .0002, Matrix.Rotation(rad(90), 4, "Y") @ Matrix.Translation((0, 0, -.0190)), smooth=False)
    p.lathe([(.0040, .0380), (.0051, .0380), (.0053, .0383), (.0053, .0490), (.0050, .0494), (.0040, .0494)], paint, seg=48, rot=M)
    p.lathe([(.0042, .0490), (.0042, .0580)], knurl, seg=48, rot=M)
    p.lathe([(.0042, .0580), (.0043, .0582), (.0043, .0594), (.0040, .0597)], red, seg=40, rot=M)
    p.lathe([(.0040, .0596), (.0029, .0597), (.0029, .0702), (.0025, .0710), (0, .0710)], paint, seg=40, rot=M)
    p.box((.0380, .0044, .0010), (.0290, 0, axis + flat + .0011), paint, .0003, 2)
    p.box((.0024, .0044, .0014), (.0112, 0, axis + flat + .0001), paint, .0003, 2)
    p.box((.0100, .0044, .0016), (.0430, 0, axis + flat - .0002), paint, .0003, 2)
    face = bpy.data.fonts.load("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf", check_existing=True)
    def words(text, size, m, at, roll):
        c = bpy.data.curves.new("mark", "FONT"); c.body = text; c.size = size; c.align_x = "CENTER"; c.align_y = "CENTER"; c.font = face; c.extrude = .00004
        o = bpy.data.objects.new("mark", c); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.update()
        t = bmesh.new(); t.from_mesh(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
        for l in list(t.loops.layers.uv): t.loops.layers.uv.remove(l)
        p.merge(t, m, False, Matrix.Translation((0, 0, axis)) @ Matrix.Rotation(rad(roll), 4, "X") @ Matrix.Translation(at))
        bpy.data.objects.remove(o)
    words("rotring 600", .0036, red, (.0030, 0, flat + .00003), 60)
    words("rotring", .0030, paint, (.0405, 0, flat + .00214), 0)
    p.done((-.390, -.125, 0), -66, density=1.8)


def ribbed(place, count=132):
    back = place.inverted()
    def hook(nt, p):
        N, L = nt.nodes.new, nt.links.new
        turn = N("ShaderNodeMapping"); turn.vector_type = "POINT"
        turn.inputs["Location"].default_value = back.to_translation(); turn.inputs["Rotation"].default_value = back.to_euler()
        L(N("ShaderNodeTexCoord").outputs["Object"], turn.inputs["Vector"])
        split = N("ShaderNodeSeparateXYZ"); L(turn.outputs[0], split.inputs[0])
        angle, times, wave = (N("ShaderNodeMath") for _ in range(3))
        angle.operation, times.operation, wave.operation = "ARCTAN2", "MULTIPLY", "SINE"
        L(split.outputs[1], angle.inputs[0]); L(split.outputs[0], angle.inputs[1])
        L(angle.outputs[0], times.inputs[0]); times.inputs[1].default_value = count; L(times.outputs[0], wave.inputs[0])
        shade = N("ShaderNodeMapRange"); shade.inputs["From Min"].default_value = -.6; shade.inputs["From Max"].default_value = .4
        L(wave.outputs[0], shade.inputs["Value"])
        tone = N("ShaderNodeMix"); tone.data_type = "RGBA"; tone.inputs[6].default_value = (.0006, .0006, .0006, 1); tone.inputs[7].default_value = (*lin("#242424")[:3], 1)
        L(shade.outputs[0], tone.inputs[0]); L(tone.outputs[2], p.inputs["Base Color"])
        b = N("ShaderNodeBump"); b.inputs["Strength"].default_value = .8; b.inputs["Distance"].default_value = .0004
        L(shade.outputs[0], b.inputs["Height"]); L(b.outputs[0], p.inputs["Normal"])
    return hook


def coating(place):
    def hook(nt, p):
        N, L = nt.nodes.new, nt.links.new
        at = N("ShaderNodeTexCoord").outputs["Object"]; last = None
        for spot, reach, colour in (((.004, -.006, .071), .0085, (.004, .060, .030, 1)), ((-.006, .007, .071), .0070, (.030, .008, .050, 1))):
            d = N("ShaderNodeVectorMath"); d.operation = "DISTANCE"; L(at, d.inputs[0]); d.inputs[1].default_value = place @ Vector(spot)
            m = N("ShaderNodeMapRange"); m.interpolation_type = "SMOOTHSTEP"; L(d.outputs["Value"], m.inputs["Value"])
            m.inputs["From Min"].default_value = reach; m.inputs["From Max"].default_value = 0
            c = N("ShaderNodeMix"); c.data_type = "RGBA"; L(m.outputs[0], c.inputs[0]); c.inputs[6].default_value = (.002, .0022, .003, 1); c.inputs[7].default_value = colour
            if last: L(last, c.inputs[6])
            last = c.outputs[2]
        L(last, p.inputs["Base Color"])
    return hook


def camera():
    p = Part("camera")
    body = mat("cam_body", "#131313", .5, .1, bump=(900, .12, .0003)); grip = mat("cam_grip", "#0c0c0c", .85, bump=(1100, .8, .0007))
    ring = mat("cam_ring", "#0a0a0a", .6)
    silver = mat("cam_silver", "#b8b4ac", .3, .9); orange = mat("cam_orange", "#d8641c", .4); ink = mat("cam_ink", "#e8e6e0", .5)
    top = 0
    p.box((.122, .040, .072), (0, 0, top), body, .006, 3)
    p.box((.098, .036, .012), (.006, .001, top + .068), body, .005, 3)
    p.prism([(-.026, -.0), (.026, 0), (.018, .017), (-.018, .017)], .046, (0, .024, top + .076), body, .003, Matrix.Rotation(rad(90), 4, "X"))
    p.box((.024, .026, .070), (-.052, -.022, top + .001), grip, .010, 4)
    p.box((.020, .020, .010), (-.052, -.020, top + .068), body, .005, 3, Matrix.Rotation(rad(12), 4, "X"))
    p.cyl(.0060, .0040, silver, (-.052, -.022, top + .078)); p.cyl(.0092, .0070, ring, (-.030, .004, top + .079)); p.cyl(.0088, .0060, ring, (-.050, .008, top + .078))
    p.cyl(.0085, .0050, ring, (.043, .002, top + .079))
    p.box((.020, .018, .003), (0, .006, top + .093), silver, .0006, 1)
    f = bpy.data.fonts.load("/System/Library/Fonts/Supplemental/Baskerville.ttc", check_existing=True)
    c = bpy.data.curves.new("sony", "FONT"); c.body = "SONY"; c.size = .0105; c.align_x = "CENTER"; c.font = f; c.extrude = .0002; c.space_character = 1.15; c.offset = .0002
    o = bpy.data.objects.new("sony", c); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.update()
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); t = bmesh.new(); t.from_mesh(me)
    for l in list(t.loops.layers.uv): t.loops.layers.uv.remove(l)
    p.merge(t, ink, False, Matrix.Translation((0, -.0223, top + .0795)) @ Matrix.Rotation(rad(90), 4, "X"))
    bpy.data.objects.remove(o)
    L = Matrix.Translation((.010, -.018, top + .040)) @ Matrix.Rotation(rad(90), 4, "X")
    barrel = mat("lens_barrel", "#101010", .42); rim = mat("lens_rim", "#0a0a0b", .16, coat=.6); cone = mat("lens_cone", "#0b0b0c", .5)
    ribs = mat("lens_ribs", "#0c0c0c", .6, hook=ribbed(L)); coated = mat("lens_glass", "#07080b", .05, coat=1., hook=coating(L))
    p.lathe([(.0335, 0), (.0335, .003)], orange, seg=64, rot=L)
    p.lathe([(.0322, .002), (.0322, .006), (.0338, .008), (.0338, .0195), (.0348, .0208), (.0356, .0210)], barrel, seg=64, rot=L)
    p.lathe([(.0356, .0210), (.0361, .0214), (.0361, .0444), (.0356, .0448)], ribs, seg=96, rot=L)
    p.lathe([(.0356, .0448), (.0350, .0450), (.0350, .0458), (.0356, .0460)], barrel, seg=64, rot=L)
    p.lathe([(.0356, .0460), (.0361, .0464), (.0361, .0586), (.0356, .0590)], ribs, seg=96, rot=L)
    p.lathe([(.0356, .0590), (.0352, .0592), (.0352, .0600), (.0357, .0602), (.03625, .0780), (.03625, .0815)], barrel, seg=64, rot=L)
    p.lathe([(.03625, .0815), (.0360, .0826), (.0352, .0830), (.0318, .0830), (.0311, .0824), (.0306, .0806), (.0302, .0802)], rim, seg=64, rot=L)
    slope = lambda r: .0802 - (.0302 - r) * .42
    p.lathe([(.0302, slope(.0302)), (.0212, slope(.0212)), (.0200, slope(.0212) - .0012)], cone, seg=64, rot=L)
    p.lathe([(.0200, slope(.0212) - .0012), (.0192, .0718), (.0184, .0714), (.0178, .0690), (.0168, .0686)], rim, seg=64, rot=L)
    p.lathe([(.0168, .0686), (.0130, .0702), (.0080, .0713), (.0040, .0717), (0, .0718)], coated, seg=48, rot=L)
    marks = bpy.data.fonts.load("/System/Library/Fonts/Supplemental/Arial.ttf", check_existing=True)
    def around(text, size, r, middle):
        c = bpy.data.curves.new("mark", "FONT"); c.body = text; c.size = size; c.align_x = "CENTER"; c.align_y = "CENTER"; c.font = marks; c.space_character = 1.06
        o = bpy.data.objects.new("mark", c); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.update()
        t = bmesh.new(); t.from_mesh(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
        for l in list(t.loops.layers.uv): t.loops.layers.uv.remove(l)
        for v in t.verts:
            far, turn = r + v.co.y, rad(middle) - v.co.x / r
            v.co = (far * math.cos(turn), far * math.sin(turn), slope(far) + .00006)
        p.merge(t, ink, False, L); bpy.data.objects.remove(o)
    around("FE 3.5-5.6/28-70 OSS", .0036, .0268, 90)
    around("0.3m/0.99ft-0.45m/1.48ft", .0030, .0268, -12)
    around("\u00d855", .0030, .0268, 207)
    p.done((.545, .200, .0004), -34, density=2.2)


def sketchbook():
    p = Part("sketchbook"); W, H, c = .279, .216, .0024; leaf = mat("sketch_pages", "#e9e6dc", .9, bump=(800, .4, .0005)); board = mat("sketch_back", "#2a1915", .5)
    p.slab(W, H, c, .006, (0, H / 2, 0), board, .0006); p.box((W - .005, H - .005, .0100), (0, H / 2 + .0008, c), leaf, .0004, 1)
    p.slab(W, H, c, .006, (0, H / 2, c + .0100), board, .0006)
    t = bmesh.new(); lay = t.loops.layers.uv.new("src"); e, r = .0007, .006
    ring = [(sx * (W / 2 - r) + r * math.cos(rad(a0 + 15 * i)) - math.copysign(e, sx), H / 2 + sy * (H / 2 - r) + r * math.sin(rad(a0 + 15 * i)) - math.copysign(e, sy)) for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for i in range(7)]
    f = t.faces.new([t.verts.new((x, y, 2 * c + .0100 + .0001)) for x, y in ring])
    for l in f.loops: l[lay].uv = (l.vert.co.x / W + .5, l.vert.co.y / H)
    p.merge(t, mat("sketch_cover", rough=.42, image="sketchbook.png", bump=(900, .12, .0002)), False, Matrix())
    p.box((W, .0050, 2 * c + .0100), (0, .0022, 0), board, .0016, 3)
    bmesh.ops.transform(p.bm, matrix=Matrix.Translation((-H / 2, W / 2, 0)) @ Matrix.Rotation(rad(-90), 4, "Z"), verts=p.bm.verts)
    p.done((.508, .3690, .0006), 0, 80, density=1.7)


def hichew():
    p = Part("hichew"); L, w, h, r = .115, .031, .0155, .0014
    foil = mat("hichew", rough=.30, image="hichew.png", bump=(260, .35, .0006), coat=.3); fold = mat("hichew_fold", "#5f1f6e", .32, bump=(420, .6, .0008), coat=.3)

    def section(v):
        run = v * (2 * h + w)
        if run < h - r: return (0, -w / 2, run)
        if run < h + r: a = (run - h + r) / (2 * r) * math.pi / 2; return (0, -w / 2 + r - r * math.cos(a), h - r + r * math.sin(a))
        if run < h + w - r: return (0, -w / 2 + run - h, h)
        if run < h + w + r: a = (run - h - w + r) / (2 * r) * math.pi / 2; return (0, w / 2 - r + r * math.sin(a), h - r + r * math.cos(a))
        return (0, w / 2, 2 * h + w - run)

    def skin(u, v):
        _, y, z = section(v); x = (u - .5) * L; k = .0005 * noise.noise((x * 90, y * 160, z * 160)) + .00016 * math.sin(u * 20 * math.pi) * (.012 < z)
        return (x, y * (1 + k / w * 2), z + k * (z > h * .9))
    p.sheet(skin, 90, 44, foil)
    for sx in (-1, 1):
        p.box((.0012, w - .0006, h - .0004), (sx * (L / 2 - .0005), 0, .0001), fold, .0004, 1)
        for sy in (-1, 1): p.box((.0010, w * .46, h * .80), (sx * (L / 2 + .0004), sy * w * .20, h * .08), fold, .0004, 1, Matrix.Rotation(rad(sy * 11), 4, "X"))
    p.done((.462, .015, .0002), 24, density=2.6)


def banner(cx, cz):
    p = Part("kungfu"); W, H = .532, .3015
    def weave(nt, pr):
        N, L = nt.nodes.new, nt.links.new
        co = N("ShaderNodeTexCoord"); a = N("ShaderNodeTexWave"); b = N("ShaderNodeTexWave"); b.bands_direction = "Z"
        for w in (a, b): w.inputs["Scale"].default_value = 420; L(co.outputs["Object"], w.inputs["Vector"])
        add = N("ShaderNodeMath"); L(a.outputs[1], add.inputs[0]); L(b.outputs[1], add.inputs[1])
        bp = N("ShaderNodeBump"); bp.inputs["Strength"].default_value = .35; bp.inputs["Distance"].default_value = .0004; L(add.outputs[0], bp.inputs["Height"]); L(bp.outputs[0], pr.inputs["Normal"])
    cloth = mat("banner_cloth", rough=.88, image="kungfu.png", hook=weave)
    pole = mat("walnut"); brass = mat("banner_brass", "#b98a3e", .3, 1.); cord = mat("banner_cord", "#b79a6a", .9)
    y0 = WALL_Y - .011
    def f(u, v):
        fall = math.sin(math.pi * v) ** .7 if 0 < v < 1 else 0
        y = y0 + fall * (.0030 * math.sin(u * 19 + 1.2 + v * 1.1) + .0018 * math.sin(u * 43 + 4 * v))
        return (cx + (u - .5) * W * (1 - .006 * fall), y, cz + (v - .5) * H)
    p.sheet(f, 72, 14, cloth)
    side = Matrix.Rotation(rad(90), 4, "Y")
    for z in (cz + H / 2 + .001, cz - H / 2 - .001):
        p.cyl(.0058, W + .026, pole, (cx - W / 2 - .013, y0 + .001, z), side, 22, .0012)
        for x in (cx - W / 2 - .0165, cx + W / 2 + .0125): p.cyl(.0070, .004, brass, (x, y0 + .001, z), side, 22, .001)
    nail = Vector((cx, WALL_Y - .010, cz + H / 2 + .046))
    for sx in (-1, 1):
        a = Vector((cx + sx * (W / 2 + .004), y0, cz + H / 2 + .0065))
        p.tube([a.lerp(nail, i / 8) - Vector((0, 0, .003 * math.sin(math.pi * i / 8))) for i in range(9)], .0011, cord, 6)
        p.lathe([(.0060, -.0028), (.0074, -.0014), (.0074, .0014), (.0060, .0028)], cord, (a.x, y0 + .001, cz + H / 2 + .001), 18, side)
    p.cyl(.0014, .014, brass, nail + Vector((0, .010, -.0012)), Matrix.Rotation(rad(90), 4, "X"), 12); p.cyl(.0042, .0014, brass, nail + Vector((0, -.003, -.0012)), Matrix.Rotation(rad(90), 4, "X"), 18)
    p.done(density=1.9)


def off_paper(x, z, edge):
    inside, near = False, 1e9
    for (ax, az), (bx, bz) in zip(edge, edge[1:] + edge[:1]):
        if (az > z) != (bz > z) and x < ax + (z - az) / (bz - az) * (bx - ax): inside = not inside
        k = max(0, min(1, ((x - ax) * (bx - ax) + (z - az) * (bz - az)) / max((bx - ax) ** 2 + (bz - az) ** 2, 1e-12)))
        near = min(near, math.hypot(x - ax - k * (bx - ax), z - az - k * (bz - az)))
    return 0 if inside else near


def drape(t):
    t = max(0, min(1, t - .15))
    return 1 - t * t * (3 - 2 * t)


def wall_things():
    paperback = mat("sheet_back", "#d8ceb8", .9)

    def flat(name, w, h, x, z, img, tilt, curl, density, y=WALL_Y - .0015, pinned=False):
        p = Part(name)
        m = mat(name, rough=.55, image=img)
        def f(u, v):
            a, b = (u - .5) * w, (v - .5) * h
            c = curl * (max(0, abs(u - .5) * 2 - .55) ** 2 * (max(0, 1 - v / .8) if pinned else 1 + v)) * 2
            return (a * math.cos(tilt) - b * math.sin(tilt) + x, y - c - .0004, a * math.sin(tilt) + b * math.cos(tilt) + z)
        p.sheet(f, 14, 6, m)
        p.done(density=density)
    flat("igor", .310, .310, .180, .4915, "igor.png", rad(-.4), .003, 2.1, pinned=True)
    flat("goals", .129, .0992, .2480, .2640, "goals.png", rad(.7), .003, 5.5)
    flat("photo", .062, .0987, .3530, .2640, "photo.png", rad(-.9), .002, 5.5)
    banner(.6345, .4915)
    for name, x, z, turn in (("egg1", -.822, -.068, -3), ("egg2", .728, -.565, 4)):
        p = Part(name); side = .076; tl = rad(turn)
        def stuck(u, v):
            a, b = (u - .5) * side, (v - .5) * side
            lift = .011 * max(0, 1 - v / .72) ** 2 * (1 + .35 * u)
            return (a * math.cos(tl) - b * math.sin(tl) + x, WALL_Y - .0012 - lift, a * math.sin(tl) + b * math.cos(tl) + z)
        p.sheet(stuck, 6, 14, mat(name, rough=.8, image=f"{name}.png"))
        p.done(density=5.5)
    p = Part("egg3"); W, H = .140, .140 * 7 / 11; tl = rad(7)
    def laid(u, v):
        a, b = (u - .5) * W, (v - .5) * H
        return (a * math.cos(tl) - b * math.sin(tl) + .022, a * math.sin(tl) + b * math.cos(tl) + .212, .0012 + .0022 * (2 * u - 1) ** 2)
    p.sheet(laid, 14, 6, mat("egg3", rough=.7, image="egg3.png"))
    p.done(density=5.5)
    outline = json.load(open(TEX / "ripped.json"))
    p = Part("ripped"); W = .158; H = W * 860 / 1400; tl = rad(-.8)
    m = mat("ripped", rough=.92, image="ripped.png")
    t = bmesh.new(); uvl = t.loops.layers.uv.new("src")
    f = t.faces.new([t.verts.new(((u - .5) * W, (v - .5) * H, 0)) for u, v in outline])
    f.normal_update()
    if f.normal.z < 0: f.normal_flip()
    bmesh.ops.triangulate(t, faces=t.faces[:])
    for q in t.faces:
        for l in q.loops:
            l[uvl].uv = (l.vert.co.x / W + .5, l.vert.co.y / H + .5)
    M = Matrix.Translation((.097, WALL_Y - .0035, .2640)) @ Matrix.Rotation(tl, 4, "Y") @ Matrix.Rotation(rad(90), 4, "X")
    p.merge(t, m, False, M)
    p.done(density=2.6)
    under = [v for u, v in outline if v > .5 and abs(u - .5) < .018 / W]
    torn = .2640 + (sum(under) / len(under) - .5) * H + .0045
    papers = [[(x + a * math.cos(t) - b * math.sin(t), z + a * math.sin(t) + b * math.cos(t)) for a, b in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
              for w, h, x, z, t in ((.310, .310, .180, .4915, rad(-.4)), (.129, .0992, .2480, .2640, rad(.7)), (.062, .0987, .3530, .2640, rad(-.9)))]
    torn_paper = [((M @ Vector(((u - .5) * W, (v - .5) * H, 0))).x, (M @ Vector(((u - .5) * W, (v - .5) * H, 0))).z) for u, v in outline]
    tape = Part("tape"); tm = mat("tape", "#eadcb4", .5)
    for x, z, a, paper, lift in ((.036, .636, 42, papers[0], .0019), (.324, .636, -42, papers[0], .0019), (.097, torn, 6, torn_paper, .0035), (.248, .312, -3, papers[1], .0019), (.353, .312, 2, papers[2], .0019)):
        c, s = math.cos(rad(a)), math.sin(rad(a))
        def stuck_down(u, v):
            p, q = (u - .5) * .036, (v - .5) * .013
            px, pz = x + p * c + q * s, z - p * s + q * c
            return px, WALL_Y - .00015 - lift * drape(off_paper(px, pz, paper) / (2.2 * lift)), pz
        tape.sheet(stuck_down, 36, 13, tm)
    tape.done(density=.8)


def lights():
    def add(kind, name, at, energy, color, **kw):
        l = bpy.data.lights.new(name, kind); l.energy = energy; l.color = color
        for k, v in kw.items(): setattr(l, k, v)
        o = bpy.data.objects.new(name, l); o.location = at; bpy.context.scene.collection.objects.link(o)
        return o
    o = add("SPOT", "key", BULB, 44, (1, .57, .22), spot_size=rad(128), spot_blend=.55, shadow_soft_size=.022)
    o.rotation_euler = BEAM.to_track_quat("-Z", "Y").to_euler()
    o = add("AREA", "floor lamp", (.40, -1.75, 1.55), 18, (1, .68, .36), shape="DISK", size=.8)
    o.rotation_euler = (Vector((.1, .2, .1)) - o.location).to_track_quat("-Z", "Y").to_euler()
    x0, x1, z0, z1 = WIN
    o = add("AREA", "sky", ((x0 + x1) / 2, WALL_Y + .13, (z0 + z1) / 2), 2.0, (.36, .62, .82), shape="RECTANGLE", size=x1 - x0, size_y=z1 - z0)
    o.rotation_euler = (rad(-90), 0, 0); o.visible_camera = False
    w = bpy.context.scene.world or bpy.data.worlds.new("w"); bpy.context.scene.world = w
    if w.node_tree is None: w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (.44, .32, .17, 1); bg.inputs[1].default_value = .11


def lamp_off():
    for n in ("key", "floor lamp"): bpy.data.objects[n].hide_render = True
    def emit(name, strength):
        next(n for n in bpy.data.materials[name].node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Strength"].default_value = strength
    emit("bulb", 0); emit("shade_inner", 0); emit("screen", 4.5)
    sky = bpy.data.objects["sky"].data; sky.energy = 6.5; sky.color = (.78, .66, .52)
    bg = next(n for n in bpy.context.scene.world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (.46, .36, .25, 1); bg.inputs[1].default_value = .16


CAM_AT, CAM_LOOK, CAM_FOV = Vector((.005, -1.09, .48)), Vector((.005, .14, .228)), 40.5


def view():
    c = bpy.data.cameras.new("view"); o = bpy.data.objects.new("view", c); bpy.context.scene.collection.objects.link(o)
    c.sensor_fit = "VERTICAL"; c.angle = rad(CAM_FOV); c.clip_start = .01
    o.location = CAM_AT; o.rotation_euler = (CAM_LOOK - CAM_AT).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = o


def build(tex):
    global TEX
    TEX = Path(tex)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    room(); lamp(); books(); plant(); bookstand(); macbook(); window(); penholder(); pocket(); rotring(); camera(); sketchbook(); hichew(); wall_things(); lights(); view()
    bpy.context.view_layer.update()
