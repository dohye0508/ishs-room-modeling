# 구역별 z_*.blend 를 한 장면으로 모은다: blender -b --factory-startup --python join_school.py -- <EX-CAD> <out_school>
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE / "spaces")]
import bpy  # noqa: E402
import school  # noqa: E402

OUT = school.k.OUT
data = {"solid": [], "doors": [], "probes": []}
for f in sorted(OUT.glob("z_*.blend")):
    with bpy.data.libraries.load(str(f)) as (src, dst):
        dst.objects = list(src.objects)
    for o in dst.objects:
        if o is not None:
            bpy.context.scene.collection.objects.link(o)
    for key, v in json.loads(f.with_suffix(".json").read_text(encoding="utf-8")).items():
        data[key] += v
first = {}
for m in sorted(bpy.data.materials, key=lambda m: m.name):          # 구역마다 생긴 같은 재질을 하나로
    first.setdefault(re.sub(r"[.]\d{3}$", "", m.name), m)
for ob in bpy.data.objects:
    if ob.type in ("MESH", "CURVE"):
        for sl in ob.material_slots:
            if sl.material:
                sl.material = first[re.sub(r"[.]\d{3}$", "", sl.material.name)]
for m in list(bpy.data.materials):
    if not m.users:
        bpy.data.materials.remove(m)
school.cameras()
sc = bpy.context.scene
w = bpy.data.worlds.new("World"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
sc.render.resolution_x, sc.render.resolution_y = 640, 460
sc.view_settings.view_transform = "Standard"
(OUT / "school.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "school.blend"))
print("JOINED", len(bpy.data.objects), "mats", len(bpy.data.materials), "solid", len(data["solid"]), "doors", len(data["doors"]))
