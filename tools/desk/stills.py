import json, math, sys, time
from pathlib import Path
import bmesh, bpy
from mathutils import Matrix, Vector
sys.path.insert(0, str(Path(__file__).parent))
import build, common
from layout import ROOM

a = sys.argv[sys.argv.index("--") + 1:]
tex, out, width, spp = a[0], Path(a[1]), int(a[2]), int(a[3])
SHOTS = json.loads((Path(__file__).parents[2] / "src/components/desk/shots.json").read_text())
names = [n for n in a[4].split(",")] if len(a) > 4 and a[4] != "all" else list(SHOTS)
states = a[5].split(",") if len(a) > 5 else ["off", "on"]
bare = len(a) > 6 and a[6] == "bare"
ASPECT, SPARE = 1.6, 1.15


def blender(v): return Vector((v[0], -v[2], v[1]))


def aim(shot):
    cam = bpy.context.scene.camera
    at, look, up = (blender(shot[k]) for k in ("at", "look", "up"))
    back = (at - look).normalized(); side = up.cross(back).normalized(); top = back.cross(side)
    cam.matrix_world = Matrix.Translation(at) @ Matrix((side, top, back)).transposed().to_4x4()
    cam.data.sensor_fit = "VERTICAL"; cam.data.sensor_height = 24; cam.data.shift_x = cam.data.shift_y = 0
    cam.data.angle_y = 2 * math.atan(math.tan(math.radians(shot["fov"]) / 2) * SPARE)
    cam.data.clip_start = shot["near"]; cam.data.dof.use_dof = True; cam.data.dof.focus_object = None
    cam.data.dof.focus_distance = (at - look).length; cam.data.dof.aperture_fstop = shot["stop"]


build.build(tex)
panel = bpy.data.objects["screen"].data; bm = bmesh.new(); bm.from_mesh(panel); bm.verts.ensure_lookup_table()
bmesh.ops.bevel(bm, geom=sorted(bm.verts, key=lambda v: v.co.z)[2:], offset=.0068, segments=12, profile=.5, affect="VERTICES")
bm.to_mesh(panel); bm.free()
nt = bpy.data.materials["screen"].node_tree; bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
page, uv, seen, eye, pick = (nt.nodes.new(f"ShaderNode{n}") for n in ("TexImage", "UVMap", "Emission", "LightPath", "MixShader"))
page.image = bpy.data.images.load(str(Path(tex) / "screen.png")); uv.uv_map = "src"; seen.inputs["Strength"].default_value = 1.1
end = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
for a_, b_ in ((uv.outputs[0], page.inputs[0]), (page.outputs[0], seen.inputs[0]), (eye.outputs["Is Camera Ray"], pick.inputs[0]),
               (bsdf.outputs[0], pick.inputs[1]), (seen.outputs[0], pick.inputs[2]), (pick.outputs[0], end.inputs[0])): nt.links.new(a_, b_)
out.mkdir(parents=True, exist_ok=True)
common.cycles(spp)
s = bpy.context.scene
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = width, round(width / ASPECT), 100
s.cycles.use_denoising = True; s.render.use_persistent_data = True
if bare:
    for o in s.objects:
        if o.type == "MESH" and o.name.split(".")[0] not in ROOM: o.visible_camera = False
    print("BARE", sorted(o.name for o in s.objects if o.type == "MESH" and o.visible_camera), flush=True)
for state in ("on", "off"):
    if state == "off": build.lamp_off()
    if state not in states: continue
    for n in names:
        t = time.time(); aim(SHOTS[n])
        s.view_settings.exposure = common.EXPOSURE + (SHOTS[n]["open"] if state == "off" else 0)
        s.render.filepath = str(out / f"{'bare' if bare else 'shot'}_{n}{'-off' if state == 'off' else ''}.png")
        bpy.ops.render.render(write_still=True); print("STILL", n, state, f"{time.time() - t:.0f}s", flush=True)
