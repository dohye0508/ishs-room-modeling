# 저장된 공간 장면의 카메라를 모두 렌더한다: blender -b <blend> --python render_space.py
# 미리보기는 최종 굽기와 같은 Cycles(CPU)로 찍는다. (EEVEE 는 이 PC 에서 연속 렌더 시 그래픽 드라이버가 죽는다)
import bpy

scene = bpy.context.scene
names = set(scene.get("hide_in_overview", "Ceiling").split(","))


def top(o):
    while o.parent:
        o = o.parent
    return o.name.split(".")[0]


hide = [o for o in scene.objects if top(o) in names]
cams = [o for o in scene.objects if o.type == "CAMERA"]
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 40

# 공간별 노출 보정 (building.EXPOSURE)
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import building as _building
bpy.context.scene.view_settings.exposure = _building.EXPOSURE.get(_os.path.splitext(_os.path.basename(bpy.data.filepath))[0], 0.0)
print("EXPOSURE", bpy.context.scene.view_settings.exposure)
scene.cycles.use_denoising = False      # 노이즈 제거는 메모리를 많이 써서 이 PC 에서 죽는다
scene.render.threads_mode = 'FIXED'
scene.render.threads = 6
scene.render.resolution_x, scene.render.resolution_y = 960, 600
for cam in cams:
    for o in hide:
        o.hide_render = "Overview" in cam.name
    scene.camera = cam
    scene.render.filepath = f"//{cam.name}.png"
    bpy.ops.render.render(write_still=True)
    print("RENDER", cam.name, flush=True)
