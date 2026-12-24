import os, sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).parent))
import build, common
a = sys.argv[sys.argv.index("--") + 1:]
build.build(a[0])
if os.environ.get("LAMP") == "off": build.lamp_off()
common.cycles(int(a[2]) if len(a) > 2 else 48)
s = bpy.context.scene
s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1600, 900, int(a[3]) if len(a) > 3 else 60
s.cycles.use_denoising = True
for v in a[4:] or [None]:
    out = Path(a[1])
    if v:
        name, nums = v.split(":"); n = [float(x) for x in nums.split(",")]
        s.camera.location = n[:3]; s.camera.rotation_euler = (Vector(n[3:6]) - Vector(n[:3])).to_track_quat("-Z", "Y").to_euler(); s.camera.data.angle = n[6] / 57.2958
        out = out.with_name(f"{out.stem}_{name}.png")
    s.render.filepath = str(out); bpy.ops.render.render(write_still=True)
