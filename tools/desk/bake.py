import json, math, subprocess, sys, time
from pathlib import Path
import bmesh, bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.interpolate import poly_3d_calc

sys.path.insert(0, str(Path(__file__).parent))
import build, common
from layout import ROOM

ATLAS = {
    "room": [n for n in ROOM if n != "curtain"],
    "curtain": ["curtain"],
    "left": ["lamp", "plant", "journal", "pens"],
    "books": [f"book_{b[0]}" for b in (*build.BOOKS, build.READING)],
    "right": ["macbook", "fieldnotes", "rotring", "camera", "sketchbook", "hichew"],
}
STACK = [f"book_{b[0]}" for b in build.BOOKS]
LIVE = {"screen", "city", "glass"}
HIDDEN = .06
SPOT = .006
WORKERS, TURN, SEEN = 4, 0, []
SHEETS = {"curtain", "plant"}
BOXY = {"desk", "window", "macbook", "fieldnotes", "journal", "sketchbook", "hichew", "lamp"} | {f"book_{b[0]}" for b in (*build.BOOKS, build.READING)}

EYES = [build.CAM_AT + Vector((x, y, z)) for x in (-.22, 0, .22) for y in (0, .3) for z in (-.1, 0, .12)]
EYES += [Vector(v) for v in ((-.09, -.55, .50), (.22, -.06, .34), (.21, -.30, .26), (-.44, -.28, .16), (-.48, -.40, .28), (.38, -.10, .10), (.50, -.13, .20), (.42, -.13, .14), (.42, -.21, .16), (-.18, -.20, .62), (-.50, -.52, .32), (-.33, -.38, .26))]

SHOTS = [(Vector((s["at"][0], -s["at"][2], s["at"][1])), Vector((s["look"][0], -s["look"][2], s["look"][1])), s) for s in json.loads((Path(__file__).parents[2] / "src/components/desk/shots.json").read_text()).values()]
EYES += [at for at, _, _ in SHOTS]


def select(obs):
    for o in bpy.data.objects:
        o.select_set(o in obs)
    bpy.context.view_layer.objects.active = obs[0]


def samples(o, f, mw):
    co = [o.data.vertices[v].co for v in f.vertices]
    pts = [f.center.copy()] + [f.center.lerp(c, .85) for c in co[:8]]
    if f.area > SPOT ** 2:
        pts += [f.center.lerp(c, .985) for c in co]
        for a, b in zip(co, co[1:] + co[:1]):
            n = min(24, max(1, math.ceil(max((a - f.center).length, (b - f.center).length, (a - b).length) / SPOT)))
            pts += [f.center + (a - f.center) * ((x + .33) / n) + (b - f.center) * ((y + .33) / n) for x in range(n) for y in range(n - x)]
    return [mw @ p for p in pts]


def hide(names, on=True):
    for n in names: bpy.data.objects[n].hide_viewport = bpy.data.objects[n].hide_render = on
    bpy.context.view_layer.update()


def visible_faces(obs):
    out = {}
    for o in obs:
        seen = [0] * len(o.data.polygons)
        for k, found in enumerate(SEEN): seen[k::WORKERS] = found[o.name]
        touched = {v for f in o.data.polygons if seen[f.index] for v in f.vertices}
        out[o.name] = [s or (1e-3 if any(v in touched for v in f.vertices) else 0) for s, f in zip(seen, o.data.polygons)]
    return out


def scout(tex, work, k):
    global TURN
    TURN = int(k); build.build(tex)
    found = {n: scouted([bpy.data.objects[n]])[n] for g in ATLAS.values() for n in g}
    (Path(work) / f"seen_{k}.json").write_text(json.dumps(found))


def scouted(obs):
    out = {}
    for o in obs:
        others = [n for n in STACK if n != o.name]
        hide(others); out.update(seen_faces([o])); hide(others, False)
    return out


def seen_faces(obs):
    dg = bpy.context.evaluated_depsgraph_get()
    scene, out = bpy.context.scene, {}
    eyes = EYES + [laptop_eye()]
    for o in obs:
        mw, seen = o.matrix_world, []
        n3 = mw.to_3x3()
        for f in list(o.data.polygons)[TURN::WORKERS]:
            n = (n3 @ f.normal).normalized()
            c = mw @ f.center; facing = [e for e in eyes if o.name in SHEETS or (e - c).dot(n) > -1e-3]
            if not facing:
                seen.append(0); continue
            pts, ok = samples(o, f, mw), 0
            for p in pts:
                for e in facing:
                    d = e - p
                    side = d.dot(n)
                    if side <= 0 and o.name not in SHEETS: continue
                    if not scene.ray_cast(dg, p + n * math.copysign(2e-4, side), d.normalized(), distance=d.length)[0]:
                        ok += 1; break
            seen.append(ok / len(pts))
        out[o.name] = seen
    return out


def laptop_eye():
    o = bpy.data.objects["screen"]; f = o.data.polygons[0]; mw = o.matrix_world
    n = (mw.to_3x3() @ f.normal).normalized()
    c = mw @ f.center
    return c + n * (.29 if n.y < 0 else -.29)


def rescue_missed(kept):
    for gone in ([], STACK, *([n] for n in STACK)):
        hide(gone); trace(kept, gone); hide(gone, False)


def trace(kept, gone):
    dg = bpy.context.evaluated_depsgraph_get()
    scene, lost, rays = bpy.context.scene, {}, 0
    screen = bpy.data.objects["screen"]
    views = [(Vector(build.CAM_AT), Vector(build.CAM_LOOK) - Vector(build.CAM_AT)), (laptop_eye(), screen.matrix_world @ screen.data.polygons[0].center - laptop_eye())]
    if not gone: views += [(at, look - at) for at, look, _ in SHOTS]
    for eye, ahead in views:
        q = ahead.to_track_quat("-Z", "Y")
        for x in range(0, 500, 2 if gone else 1):
            for y in range(0, 300, 2 if gone else 1):
                rays += 1
                ok, at, n, face, o, _ = scene.ray_cast(dg, eye, q @ Vector(((x / 499 - .5) * 2, (y / 299 - .5) * 1.3, -1)).normalized())
                if ok and o.name in kept and not kept[o.name][face]: lost.setdefault(o.name, set()).add(face)
    print("PREP rays", rays, "without", gone, "lost", {k: len(v) for k, v in lost.items()})
    assert sum(map(len, lost.values())) <= 12, "visible faces would be deleted"
    for name, faces in lost.items():
        for face in faces:
            kept[name][face] = 1
            bpy.data.objects[name].data.attributes["seen"].data[face].value = True


def islands(me, uv):
    parent = list(range(len(me.polygons)))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    first = {}
    for f in me.polygons:
        for li in f.loop_indices:
            u = uv[li].uv
            k = (me.loops[li].vertex_index, round(u.x, 6), round(u.y, 6))
            if k in first: parent[find(f.index)] = find(first[k])
            else: first[k] = f.index
    out = {}
    for f in me.polygons:
        out.setdefault(find(f.index), []).append(f.index)
    return out.values()


def weight(share, isl, me):
    total = sum(share[fi] * me.polygons[fi].area for fi in isl) / max(sum(me.polygons[fi].area for fi in isl), 1e-12)
    return HIDDEN if not total else .45 if total < .5 else 1


def hang(o):
    me = o.data; bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    lay = bm.loops.layers.uv.get("bake") or bm.loops.layers.uv.new("bake")
    left, panels, rod = set(bm.faces), [], []
    while left:
        part, todo = set(), [left.pop()]
        while todo:
            f = todo.pop(); part.add(f)
            for g in {g for e in f.edges for g in e.link_faces} & left: left.discard(g); todo.append(g)
        (panels if len(part) > 100 else rod).append(part)
    spread = []
    for part in panels:
        verts = {v for f in part for v in f.verts}; low = min(v.co.z for v in verts)
        hem = {v for v in verts if v.co.z - low < 1e-5}
        ends = [v for v in hem if sum(e.other_vert(v) in hem for e in v.link_edges) == 1]
        v, along, at = min(ends, key=lambda v: v.co.x), {}, 0
        while v:
            column = v
            while column:
                along[column] = at; up = [e.other_vert(column) for e in column.link_edges if e.other_vert(column).co.z > column.co.z + 1e-4]
                column = up[0] if up else None
            nxt = [e for e in v.link_edges if e.other_vert(v) in hem and e.other_vert(v) not in along]
            if not nxt: break
            at += nxt[0].calc_length(); v = nxt[0].other_vert(v)
        assert len(along) == len(verts), "curtain columns missed some cloth"
        spread.append((part, along, at, low, max(v.co.z for v in verts)))
    total, start = sum(s[2] for s in spread), .01
    for part, along, wide, low, high in spread:
        span = (.98 - .02 * (len(spread) - 1)) * wide / total
        for f in part:
            for l in f.loops: l[lay].uv = (start + span * along[l.vert] / wide, .08 + .91 * (l.vert.co.z - low) / (high - low))
        start += span + .02
    pipe = [f for part in rod for f in part]
    for i, f in enumerate(pipe):
        ordered = sorted(f.loops, key=lambda l: l.vert.co.x); middle = (ordered[0].vert.co.x + ordered[-1].vert.co.x) / 2
        tall = sum((l.vert.co.z for l in f.loops)) / len(f.loops)
        for l in f.loops: l[lay].uv = (.99 if l.vert.co.x > middle else .01, (.005 + .06 * (i + (.75 if l.vert.co.z > tall else .25)) / len(pipe)))
    bm.to_mesh(me); bm.free()


def unwrap(obs, seen):
    if [o.name for o in obs] == ["curtain"]:
        hang(obs[0]); me = obs[0].data
        me.uv_layers.active = me.uv_layers["bake"]; me.uv_layers["bake"].active_render = True
        return
    for o in obs:
        me = o.data
        me.uv_layers.active = me.uv_layers.new(name="bake")
        me.uv_layers["bake"].active_render = True
        select([o])
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(75 if o.name in BOXY else 62), island_margin=.002, area_weight=0, correct_aspect=False, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = me.uv_layers["bake"].data
        for isl in islands(me, uv):
            loops = [l for fi in isl for l in me.polygons[fi].loop_indices]
            a3 = sum(me.polygons[fi].area for fi in isl)
            a2 = 0
            for fi in isl:
                p = [uv[l].uv for l in me.polygons[fi].loop_indices]
                a2 += abs(sum(p[i].x * p[i - 1].y - p[i - 1].x * p[i].y for i in range(len(p)))) / 2
            k = math.sqrt(a3 / max(a2, 1e-12)) * o["density"] * weight(seen[o.name], isl, me)
            c = sum((uv[l].uv for l in loops), Vector((0, 0))) / len(loops)
            for l in loops:
                uv[l].uv = (uv[l].uv - c) * k + c
    select(obs)
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, rotate_method="CARDINAL", scale=True, margin_method="FRACTION", margin=.002, shape_method="CONVEX")
    bpy.ops.object.mode_set(mode="OBJECT")
    for o in obs:
        me, thin, seen_area = o.data, 0, 1e-12
        uv = me.uv_layers["bake"].data
        for isl in islands(me, uv):
            area = sum(me.polygons[fi].area * (seen[o.name][fi] > 0) for fi in isl)
            pts = [uv[l].uv for fi in isl for l in me.polygons[fi].loop_indices]
            flat = 0
            for fi in isl:
                q = [uv[l].uv for l in me.polygons[fi].loop_indices]
                flat += abs(sum(q[i].x * q[i - 1].y - q[i - 1].x * q[i].y for i in range(len(q)))) / 2
            long = max(max(q.x for q in pts) - min(q.x for q in pts), max(q.y for q in pts) - min(q.y for q in pts), 1e-9)
            seen_area += area; thin += area * (flat / long * 4096 < 3)
        print("PREP", o.name, f"thin strips {100 * thin / seen_area:.2f}% of visible area")


def prepare(tex, work):
    crew = [subprocess.Popen([bpy.app.binary_path, "-b", "--factory-startup", "--python-exit-code", "1", "-P", __file__, "--", "scout", tex, work, str(k)], stdout=subprocess.DEVNULL) for k in range(WORKERS)]
    assert not any([c.wait() for c in crew]), "a visibility worker failed"
    SEEN.extend(json.loads((Path(work) / f"seen_{k}.json").read_text()) for k in range(WORKERS))
    build.build(tex)
    named = {n for g in ATLAS.values() for n in g} | LIVE
    assert named == {o.name for o in bpy.data.objects if o.type == "MESH"}, "every mesh needs an atlas"
    kept = {}
    for g in ATLAS.values():
        obs = [bpy.data.objects[n] for n in g]
        t = time.time(); seen = visible_faces(obs); kept.update(seen)
        for o in obs:
            a = o.data.attributes.new("seen", "BOOLEAN", "FACE")
            a.data.foreach_set("value", [v > 0 for v in seen[o.name]])
        unwrap(obs, seen)
        used = sum(abs(sum(p[i].x * p[i - 1].y - p[i - 1].x * p[i].y for i in range(len(p)))) / 2
                   for o in obs for p in [[o.data.uv_layers["bake"].data[l].uv for l in f.loop_indices] for f in o.data.polygons])
        print("PREP", g[0], f"visible {sum(v > 0 for s in seen.values() for v in s)}/{sum(map(len, seen.values()))} fill {used:.2f} {time.time() - t:.0f}s")
    rescue_missed(kept)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(work) / "desk.blend"))


def bake_pass(obs, img, clear=True, **kw):
    for m in bpy.data.materials:
        nt = m.node_tree
        n = nt.nodes.get("BAKE") or nt.nodes.new("ShaderNodeTexImage")
        n.name = "BAKE"; n.image = img
        for q in nt.nodes: q.select = False
        n.select = True; nt.nodes.active = n
    select(obs)
    bpy.ops.object.bake(margin=6, margin_type="EXTEND", use_clear=clear, target="IMAGE_TEXTURES", uv_layer="bake", **kw)


def denoise(noisy, albedo, size, path):
    s = bpy.data.scenes.new("dn"); s.render.resolution_x = s.render.resolution_y = size; s.render.resolution_percentage = 100
    s.render.engine = "BLENDER_WORKBENCH"
    s.camera = bpy.data.objects["view"]; s.collection.objects.link(s.camera)
    t = bpy.data.node_groups.new("dn", "CompositorNodeTree"); s.compositing_node_group = t
    t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    a, b = t.nodes.new("CompositorNodeImage"), t.nodes.new("CompositorNodeImage"); a.image, b.image = noisy, albedo
    d, o = t.nodes.new("CompositorNodeDenoise"), t.nodes.new("NodeGroupOutput")
    t.links.new(a.outputs[0], d.inputs["Image"]); t.links.new(b.outputs[0], d.inputs["Albedo"]); t.links.new(d.outputs[0], o.inputs[0])
    src = bpy.data.scenes["Scene"]
    for k in ("view_transform", "look", "exposure"):
        setattr(s.view_settings, k, getattr(src.view_settings, k))
    s.render.dither_intensity = 1; s.render.image_settings.file_format = "PNG"; s.render.image_settings.color_mode = "RGB"
    s.render.filepath = str(path)
    bpy.ops.render.render(write_still=True, scene="dn")


def atlas(name, work, size, samples, lamp="on"):
    work = Path(work); common.cycles(samples); out = name
    if lamp == "off": build.lamp_off(); out = f"{name}-off"
    obs = [bpy.data.objects[n] for n in ATLAS[name]]
    s = bpy.context.scene; s.render.bake.view_from = "ACTIVE_CAMERA"
    def image(n):
        i = bpy.data.images.new(n, size, size, float_buffer=True, alpha=False); i.colorspace_settings.name = "Linear Rec.709"; return i
    t = time.time(); lit, alb = image("lit"), image("albedo")
    lower = STACK[:-1] if name == "books" else []
    bake_pass([o for o in obs if o.name not in lower], lit, type="COMBINED")
    for below, above in zip(lower, STACK[1:]):
        hide([above]); bake_pass([bpy.data.objects[below]], lit, clear=False, type="COMBINED"); hide([above], False)
    s.cycles.samples = 4
    bake_pass(obs, alb, type="DIFFUSE", pass_filter={"COLOR"})
    for i, n in ((lit, "lit"), (alb, "albedo")):
        i.filepath_raw = str(work / f"{out}_{n}.exr"); i.file_format = "OPEN_EXR"; i.save()
    lit, alb = (bpy.data.images.load(str(work / f"{out}_{n}.exr")) for n in ("lit", "albedo"))
    denoise(lit, alb, size, work / f"{out}.png")
    print("BAKED", out, size, samples, f"{time.time() - t:.0f}s")


def covered(name, size):
    mask = np.zeros((size, size), bool); flat = mask.copy(); slim = []
    for n in ATLAS[name]:
        me = bpy.data.objects[n].data; uv = me.uv_layers["bake"].data; seen = me.attributes["seen"].data
        me.calc_loop_triangles()
        for t in me.loop_triangles:
            if not seen[t.polygon_index].value: continue
            q = np.array([uv[l].uv for l in t.loops]) * size - .5
            lo, hi = np.maximum(np.ceil(q.min(0) - 1e-3), 0).astype(int), np.minimum(np.floor(q.max(0) + 1e-3), size - 1).astype(int)
            a, b, c = q; area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if (hi < lo).any() or abs(area) < 1e-9:
                slim.append((n, t.polygon_index, q.mean(0))); continue
            x, y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
            u = ((b[0] - x) * (c[1] - y) - (b[1] - y) * (c[0] - x)) / area
            v = ((c[0] - x) * (a[1] - y) - (c[1] - y) * (a[0] - x)) / area
            inside = (u > -1e-4) & (v > -1e-4) & (u + v < 1.0001)
            if not inside.any(): slim.append((n, t.polygon_index, q.mean(0)))
            mask[y[inside], x[inside]] = True
            if n in ("wall", "floor", "desk"): flat[y[inside], x[inside]] = True
    core = flat & np.roll(flat, 1, 0) & np.roll(flat, -1, 0) & np.roll(flat, 1, 1) & np.roll(flat, -1, 1)
    inner = core.copy()
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1): inner |= np.roll(core, (dy, dx), (0, 1))
    mask &= ~(flat & inner) | core
    near = mask.copy(); near[1:] |= mask[:-1]; near[:-1] |= mask[1:]; near[:, 1:] |= mask[:, :-1]; near[:, :-1] |= mask[:, 1:]
    texel = lambda q: tuple(np.clip(np.round(q), 0, size - 1).astype(int))
    borrowed, around = {}, {}
    for n, face, q in slim:
        x, y = texel(q)
        if near[y, x] or (y, x) in borrowed: continue
        if n not in around:
            around[n] = {}
            for f in bpy.data.objects[n].data.polygons:
                for v in f.vertices: around[n].setdefault(v, []).append(f.index)
        source = touching(bpy.data.objects[n].data, around[n], face, mask, size, texel)
        if source: borrowed[y, x] = source
    return mask, borrowed


def touching(me, around, face, mask, size, texel):
    uv, seen, start = me.uv_layers["bake"].data, me.attributes["seen"].data, me.polygons[face]
    ring, met = {face}, {face}
    for _ in range(4):
        found = []
        for f in (me.polygons[i] for i in ring):
            for v in f.vertices:
                for g in (me.polygons[i] for i in around[v]):
                    if not seen[g.index].value: continue
                    corners = {w: np.array(uv[l].uv) * size - .5 for w, l in zip(g.vertices, g.loop_indices)}
                    inward = np.mean(list(corners.values()), 0) - corners[v]
                    x, y = texel(corners[v] + inward * min(1, 2 / max(np.hypot(*inward), 1e-9)))
                    if mask[y, x]: found.append((round(g.normal.dot(start.normal), 4), -g.index, (y, x)))
        if found: return max(found)[2]
        ring = {i for f in ring for v in me.polygons[f].vertices for i in around[v]} - met; met |= ring
    return None


def shown(size):
    o = bpy.data.objects["curtain"]; me = o.data; uv = me.uv_layers["bake"].data
    eye = o.matrix_world.inverted() @ bpy.context.scene.camera.matrix_world.translation
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [f.vertices[:] for f in me.polygons])
    out = np.zeros((size, size), bool)
    for f in me.polygons:
        q = [uv[l].uv * size for l in f.loop_indices]; p = [me.vertices[v].co for v in f.vertices]
        flat = [Vector((a.x, a.y, 0)) for a in q]
        for y in range(int(min(a.y for a in q)), int(max(a.y for a in q)) + 1, 2):
            for x in range(int(min(a.x for a in q)), int(max(a.x for a in q)) + 1):
                if x >= size or y >= size: continue
                w = poly_3d_calc(flat, Vector((x + .5, y + .5, 0)))
                if min(w) < -1e-3: continue
                at = sum((c * k for c, k in zip(p, w)), Vector()); way = at - eye
                hit = tree.ray_cast(eye, way.normalized())
                if hit[3] is None or hit[3] > way.length - 6e-4: out[y:y + 2, x] = True
    return out


def bevels(px, size):
    me = bpy.data.objects["window"].data; uv = me.uv_layers["bake"].data; edges = {}
    corner = lambda f: {v: np.array(uv[l].uv) * size for v, l in zip(f.vertices, f.loop_indices)}
    for f in me.polygons:
        for e in f.edge_keys: edges.setdefault(e, []).append(f)
    texel = lambda q: tuple(np.clip(np.floor(q), 0, size - 1).astype(int)[::-1])
    for f in me.polygons:
        slim = corner(f)
        if np.ptp(list(slim.values()), 0).min() > 1.5: continue
        for e in f.edge_keys:
            for g in edges[e]:
                wide = corner(g)
                if g == f or np.ptp(list(wide.values()), 0).min() < 4 or max(np.abs(slim[v] - wide[v]).max() for v in e) > .01: continue
                a, b = slim[e[0]], slim[e[1]]
                across, inward = (np.mean(list(c.values()), 0) - (a + b) / 2 for c in (slim, wide))
                step = inward / np.hypot(*inward) * 1.5
                for t in np.linspace(0, 1, int(np.hypot(*(b - a))) * 2 + 2):
                    edge = a + (b - a) * t; to, source = texel(edge + across), texel(edge + step)
                    if px[to][:3].max() < .75 * px[source][:3].max(): px[to] = px[source] * .9


def seams(name, work, reach=8):
    for path in (Path(work) / f"{name}.png", Path(work) / f"{name}-off.png"):
        i = bpy.data.images.load(str(path)); i.colorspace_settings.name = "Non-Color"; size = i.size[0]
        px = np.empty(size * size * i.channels, np.float32); i.pixels.foreach_get(px); px = px.reshape(size, size, i.channels)
        known, borrowed = covered(name, size); before = px.copy()
        for at, source in borrowed.items(): px[at] = px[source]; known[at] = True
        if name == "room": bevels(px, size)
        if name == "curtain":
            known &= shown(size) & (px[..., :3].max(2) > .05)
            for _ in range(4): known &= np.roll(known, 1, 0) & np.roll(known, -1, 0) & np.roll(known, 1, 1) & np.roll(known, -1, 1)
        for _ in range(90 if name == "curtain" else reach):
            total, count = np.zeros_like(px), np.zeros((size, size, 1), np.float32)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                near = np.roll(known, (dy, dx), (0, 1))[..., None]
                total += np.roll(px, (dy, dx), (0, 1)) * near; count += near
            grow = ~known & (count[..., 0] > 0)
            px[grow] = (total / np.maximum(count, 1))[grow]; known |= grow
        if name == "curtain":
            cloth = px[int(.08 * size):int(.99 * size)]; tall = np.pad(cloth, ((24, 24), (0, 0), (0, 0)), "edge")
            cloth[:] = sum(tall[k:k + len(cloth)] for k in range(49)) / 49
        i.pixels.foreach_set(px.ravel()); i.filepath_raw = str(path); i.file_format = "PNG"; i.save()
        print("BAKED seams", path.name, f"{100 * (np.abs(px - before).max(2) > .1).mean():.2f}% of texels changed")


def export(work):
    for name, g in ATLAS.items():
        m = bpy.data.materials.new(f"atlas_{name}")
        for n in g:
            o = bpy.data.objects[n]; me = o.data
            bm = bmesh.new(); bm.from_mesh(me); lay = bm.faces.layers.bool["seen"]
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if not f[lay]], context="FACES")
            for f in bm.faces: f.material_index = 0
            bm.to_mesh(me); bm.free()
            me.materials.clear(); me.materials.append(m)
            me.uv_layers.remove(me.uv_layers["src"])
            for a in [a.name for a in me.attributes if a.name == "seen"]: me.attributes.remove(me.attributes[a])
    bpy.data.objects.remove(bpy.data.objects["city"])
    for n in ("screen", "glass"):
        bpy.data.objects[n].data.materials.clear()
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    select(meshes)
    bpy.ops.export_scene.gltf(filepath=str(Path(work) / "desk.glb"), export_format="GLB", use_selection=True, export_normals=False,
                              export_materials="EXPORT", export_animations=False, export_yup=True, export_extras=False)
    print("EXPORT tris", sum(len(f.vertices) - 2 for o in meshes for f in o.data.polygons))


if __name__ == "__main__":
    cmd, *a = sys.argv[sys.argv.index("--") + 1:]
    {"prepare": prepare, "scout": scout, "atlas": lambda n, w, r, k, *lamp: atlas(n, w, int(r), int(k), *lamp), "seams": seams, "export": export}[cmd](*a)
