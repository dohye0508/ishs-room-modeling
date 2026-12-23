# 카메라별 미리보기: blender -b school.blend --python render_school.py -- <출력 폴더> <샘플> <이름,이름|all>
import sys
import time

import bpy

out, spp, names = sys.argv[sys.argv.index("--") + 1:][:3]
out = str(__import__("pathlib").Path(__file__).parent / out)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces = int(spp), True, 4
sc.render.use_persistent_data = True
sc.render.image_settings.file_format = "JPEG"
sc.render.resolution_percentage = int(__import__("os").environ.get("PCT", "60"))
t = time.time()
for c in [o for o in bpy.data.objects if o.type == "CAMERA"]:
    if names != "all" and not any(c.name == n or c.name.split("_")[0] == n for n in names.split(",")):
        continue
    sc.camera = c
    sc.render.filepath = f"{out}/{c.name}.jpg"
    bpy.ops.render.render(write_still=True)
print("RENDERED", round(time.time() - t, 1))
