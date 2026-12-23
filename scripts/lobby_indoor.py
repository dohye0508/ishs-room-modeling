# lobby.blend 에서 유리 너머 외부(중정)를 지워 실내만 남기고, 장면 렌더 6장을 다시 찍는다.
import bpy

sc = bpy.context.scene
gone = [o for o in sc.objects if "courtyard" in o.name.lower()
        or any("courtyard" in p.name.lower() for p in [o.parent, getattr(o.parent, "parent", None)] if p)]
print("REMOVED", len(gone), sorted({o.name.split(".")[0] for o in gone}))
for o in gone:
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.wm.save_mainfile()
ceil = bpy.data.objects.get("Ceiling")
hidden = list(ceil.children_recursive) if ceil else []
for cam in [o for o in sc.objects if o.type == "CAMERA" and o.name.startswith("Cam_") and "Spin" not in o.name]:
    for o in hidden:
        o.hide_render = cam.name == "Cam_Overview"
    sc.camera = cam
    sc.render.filepath = bpy.path.abspath(f"//render_{cam.name}.png")
    bpy.ops.render.render(write_still=True)
    print("RENDER", cam.name, flush=True)
