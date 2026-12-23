# lobby.blend 를 열어 로비 중앙에서 10도 간격 36장을 렌더한다.
import math
import sys
from pathlib import Path

import bpy

out = Path(sys.argv[sys.argv.index("--") + 1])
out.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
cam = bpy.data.objects.new("Cam_Spin36", bpy.data.cameras.new("Cam_Spin36"))
scene.collection.objects.link(cam)
cam.data.lens, cam.data.clip_start = 16, 0.02
cam.location = (7.6, 4.6, 1.55)
scene.camera = cam
scene.render.resolution_x, scene.render.resolution_y = 800, 600
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 88
for i in range(36):
    cam.rotation_euler = (math.radians(88), 0, math.radians(-10 * i))
    if (out / f"f{i:02d}.jpg").exists():
        continue
    scene.render.filepath = str(out / f"f{i:02d}.jpg")
    bpy.ops.render.render(write_still=True)
print("LOBBY SPIN DONE")
