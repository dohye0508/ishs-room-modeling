# 절차적 질감을 이미지로 구워 GLB 에 담는다 (웹 3D 뷰어용).
#   blender -b <파일.blend> --python bake_glb.py -- <출력 폴더> scene <이름>      장면 전체 -> <이름>.glb
#   blender -b <파일.blend> --python bake_glb.py -- <출력 폴더> objects [a-b]     조립체(NN_이름)별 GLB
import math
import sys
import time
from pathlib import Path

import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:]
OUT, MODE = Path(ARGS[0]), ARGS[1]
OUT.mkdir(parents=True, exist_ok=True)
T0 = time.time()
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 16          # 가는 무늬가 모아레로 깨지지 않게 픽셀당 여러 번 표본
scene.cycles.use_denoising = False
scene.render.bake.margin = 6


def log(*a):
    print("BAKE", round(time.time() - T0, 1), *a, flush=True)


def select(objs, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_set(False)
        o.hide_viewport = o.hide_select = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


def base_source(mat):
    """(Principled 노드, Base Color 에 연결된 소켓 또는 None)"""
    if not mat or not mat.use_nodes:
        return None, None
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        return None, None
    links = bsdf.inputs["Base Color"].links
    return bsdf, (links[0].from_socket if links else None)


def area(obj):
    s = obj.matrix_world.to_scale()
    return sum(p.area for p in obj.data.polygons) * abs(s.x * s.y)


def bake_group(objs, tag):
    """objs: 한 묶음(장면 또는 조립체)의 MESH/FONT 오브젝트. 재질별로 합치고 굽는다. 결과 오브젝트 목록 반환."""
    fonts = [o for o in objs if o.type == "FONT"]
    if fonts:
        select(fonts)
        bpy.ops.object.convert(target="MESH")
    objs = [o for o in objs if o.type == "MESH" and o.data.polygons]
    select(objs)
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    groups = {}
    for o in objs:
        mat = o.data.materials[0] if o.data.materials else None
        groups.setdefault(mat.name if mat else "", []).append(o)
    out = []
    for name, members in groups.items():
        mat = members[0].data.materials[0] if name else None
        bsdf, src = base_source(mat)
        procedural = src is not None and src.node.type != "TEX_IMAGE"
        if not procedural:
            for o in members:                      # 사진 텍스처는 UV 가 있어야 하므로 합칠 때 이름을 맞춘다
                if not o.data.uv_layers:
                    o.data.uv_layers.new(name="UVMap")
                o.data.uv_layers[0].name = "UVMap"
        else:
            for o in members:
                while o.data.uv_layers:
                    o.data.uv_layers.remove(o.data.uv_layers[0])
        select(members)
        if len(members) > 1:
            bpy.ops.object.join()
        obj = bpy.context.view_layer.objects.active
        obj.name = f"{tag}.{name or 'plain'}"
        out.append(obj)
        if not procedural:
            continue
        if name.endswith(".plastic") or area(obj) < 0.3:     # 거의 단색인 질감은 굽지 않고 기본색으로
            new = mat.copy()
            obj.data.materials.clear()
            obj.data.materials.append(new)
            bsdf, _ = base_source(new)
            for key in ("Base Color", "Roughness", "Normal", "Metallic"):
                for link in list(bsdf.inputs[key].links):
                    new.node_tree.links.remove(link)
            continue
        new = mat.copy()
        obj.data.materials.clear()
        obj.data.materials.append(new)
        bsdf, src = base_source(new)
        obj.data.uv_layers.new(name="UVMap")
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
        bpy.ops.object.mode_set(mode="OBJECT")
        a = area(obj)
        size = (4096 if a > 60 else 2048 if a > 6 else 1024 if a > 0.4 else 512) if MODE == "scene" else \
            (4096 if a > 6 else 2048 if a > 0.5 else 1024)
        img = bpy.data.images.new(f"{tag}_{name}"[:60], size, size, alpha=False)
        nt = new.node_tree
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        emit = nt.nodes.new("ShaderNodeEmission")
        outn = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output)
        surf = outn.inputs["Surface"].links[0].from_socket
        nt.links.new(src, emit.inputs["Color"])
        nt.links.new(emit.outputs[0], outn.inputs["Surface"])
        nt.nodes.active = tex
        select([obj])
        bpy.ops.object.bake(type="EMIT")
        nt.links.new(surf, outn.inputs["Surface"])
        nt.nodes.remove(emit)
        for key in ("Base Color", "Roughness", "Normal", "Metallic"):   # 절차적 연결은 내보낼 수 없으므로 끊는다
            for link in list(bsdf.inputs[key].links):
                nt.links.remove(link)
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        img.pack()
        log(tag, name, "area", round(a, 1), "tex", size)
    return out


def export(objs, path):
    select(objs)
    bpy.ops.export_scene.gltf(filepath=str(path), use_selection=True, export_apply=True, export_yup=True,
                              export_image_format="JPEG", export_image_quality=85)
    log("EXPORTED", path.name, round(path.stat().st_size / 1e6, 1), "MB")


if MODE == "scene":
    name = ARGS[2]
    objs = [o for o in scene.objects if o.type in {"MESH", "FONT"}]
    export(bake_group(objs, name), OUT / f"{name}.glb")
else:
    rng = [int(v) for v in ARGS[2].split("-")] if len(ARGS) > 2 else [0, 99]
    roots = [o for o in scene.objects if o.type == "EMPTY" and o.parent is None and o.name[:2].isdigit()
             and not o.name.endswith("_backdrop")]
    for root in sorted(roots, key=lambda o: o.name):
        if not rng[0] <= int(root.name[:2]) <= rng[1] or (OUT / f"{root.name}.glb").exists():
            continue
        objs = [o for o in root.children_recursive if o.type in {"MESH", "FONT"}]
        export(bake_group(objs, root.name), OUT / f"{root.name}.glb")
log("DONE")
