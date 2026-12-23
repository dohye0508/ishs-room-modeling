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
import os
DEBUG = int(os.environ.get("BAKE_DEBUG", "0"))
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 16          # 가는 무늬가 모아레로 깨지지 않게 픽셀당 여러 번 표본

# 공간별 노출 보정 (building.EXPOSURE)
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import building as _building
bpy.context.scene.view_settings.exposure = _building.EXPOSURE.get(_os.path.splitext(_os.path.basename(bpy.data.filepath))[0], 0.0)
print("EXPOSURE", bpy.context.scene.view_settings.exposure)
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


def bake_lit(objs, tag):
    """조명·그림자·요철까지 표면에 굽는다(라이트맵). 뷰어는 이 텍스처를 조명 없이 그대로 그린다."""
    scene.cycles.samples = int(ARGS[3]) if len(ARGS) > 3 else 24
    scene.cycles.use_denoising = os.environ.get("BAKE_DENOISE", "1") == "1"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 6
    bk = scene.render.bake
    bk.use_pass_direct = bk.use_pass_indirect = bk.use_pass_diffuse = bk.use_pass_emit = True
    bk.use_pass_transmission = True
    bk.use_pass_glossy = False
    for o in scene.objects:
        o.hide_render = False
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
    joined = []
    for name, members in groups.items():
        for o in members:
            while o.data.uv_layers:
                o.data.uv_layers.remove(o.data.uv_layers[0])
        select(members)
        if len(members) > 1:
            bpy.ops.object.join()
        obj = bpy.context.view_layer.objects.active
        obj.name = f"{tag}.{name or 'plain'}"
        joined.append((name, obj))
    tmp = OUT / "_lit"
    tmp.mkdir(exist_ok=True)
    out, swaps = [], []
    for i, (name, obj) in enumerate(joined):
        out.append(obj)
        if name.startswith("shell__"):
            continue
        mat = obj.data.materials[0] if obj.data.materials else None
        bsdf, _ = base_source(mat)
        if not bsdf:
            continue
        alpha = bsdf.inputs["Alpha"].default_value
        if alpha < 0.999 or bsdf.inputs["Alpha"].links:          # 유리는 굽지 않고 투명 재질 그대로
            continue
        if bsdf.inputs["Metallic"].default_value > 0.3:          # 금속은 확산색으로 구워야 검게 나오지 않는다
            for link in list(bsdf.inputs["Metallic"].links):
                mat.node_tree.links.remove(link)
            bsdf.inputs["Metallic"].default_value = 0.0
        obj.data.uv_layers.new(name="UVMap")
        select([obj])
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
        bpy.ops.object.mode_set(mode="OBJECT")
        a = area(obj)
        size = 4096 if a > 60 else 2048 if a > 8 else 1024 if a > 1 else 512 if a > 0.1 else 256
        size = min(size, int(os.environ.get("BAKE_MAX", "4096")))
        if os.environ.get("BAKE_LEAN"):   # 여러 공간을 한꺼번에 띄우므로 텍스처를 아낀다
            size = 1024 if a > 10 else 512 if a > 1.2 else 256
        if os.environ.get("BAKE_RULE") == "building":   # 건물 전체: 구역·구간별로 나뉜 큰 표면
            size = min(2048 if a > 260 else 1024 if a > 30 else 512 if a > 4 else 256, int(os.environ.get("BAKE_MAX", "2048")))
        if DEBUG:
            size = 256
            if i >= DEBUG:
                break
        img = bpy.data.images.new(f"lit_{i:03d}", size, size, alpha=False, float_buffer=True)
        nt = mat.node_tree
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.nodes.active = tex
        bpy.ops.object.bake(type="COMBINED")
        path = tmp / f"lit_{i:03d}.jpg"                           # 렌더와 같은 톤(AgX)으로 변환해 저장
        scene.render.image_settings.file_format = "JPEG"
        scene.render.image_settings.quality = 88
        img.save_render(str(path), scene=scene)
        done = bpy.data.images.load(str(path))
        done.pack()
        tex.image = done
        bpy.data.images.remove(img)
        new = bpy.data.materials.new(f"lit_{i:03d}")             # 내보낼 재질: 구운 이미지만 가진 단순 재질
        new.use_nodes = True
        b2 = next(n for n in new.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        t2 = new.node_tree.nodes.new("ShaderNodeTexImage")
        t2.image = done
        new.node_tree.links.new(t2.outputs["Color"], b2.inputs["Base Color"])
        new["lit"] = 1
        obj["lit"] = 1
        swaps.append((obj, new))
        nt.nodes.remove(tex)
        # 굽는 동안 다른 표면에 비치는 빛은 원래 재질로 계산돼야 하므로, 원래 재질은 다음 오브젝트가 쓰지 않는 한 그대로 둔다
        log(tag, f"{i + 1}/{len(joined)}", name[:40], "area", round(a, 1), "tex", size)
    for obj, new in swaps:
        obj.data.materials.clear()
        obj.data.materials.append(new)
    return out


if MODE == "lit":
    name = ARGS[2]
    if os.environ.get("LINK"):          # 건물로 잇기: 문·개구부를 뚫고 필요 없는 부분을 지운 뒤 굽는다
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import building
        building.apply(os.environ["LINK"])
    objs = [o for o in scene.objects if o.type in {"MESH", "FONT"}]
    keep = [k for k in os.environ.get("FURN_KEEP", "").split(",") if k]
    if keep:      # 가구만 내보내기: 벽·바닥·천장은 빛 계산에만 쓰고 굽지도 내보내지도 않는다
        from fnmatch import fnmatch
        shells = {}
        for o in objs:
            names = [o.name] + ([o.parent.name] if o.parent else [])
            if any(fnmatch(n, k) for n in names for k in keep) or o.type != "MESH":
                continue
            for slot in o.material_slots:
                m = slot.material
                if m is None or m.name.startswith("shell__"):
                    continue
                if m.name not in shells:
                    c = m.copy(); c.name = "shell__" + m.name; shells[m.name] = c
                slot.material = shells[m.name]
            if not o.material_slots:
                if "" not in shells:
                    shells[""] = bpy.data.materials.new("shell__plain")
                o.data.materials.append(shells[""])
    res = bake_lit(objs, name)
    res = [o for o in res if ".shell__" not in o.name]
    select(res)
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}.glb"), use_selection=True, export_apply=True,
                              export_yup=True, export_image_format="JPEG", export_image_quality=88,
                              export_extras=True)
    log("EXPORTED", name, round((OUT / f"{name}.glb").stat().st_size / 1e6, 1), "MB")
    for part in filter(None, os.environ.get("GLB_SPLIT", "").split(",")):   # 구역별로도 따로 내보낸다
        sub = [o for o in res if o.name.startswith(f"{name}.{part}_")]
        if sub:
            select(sub)
            bpy.ops.export_scene.gltf(filepath=str(OUT / f"{name}_{part}.glb"), use_selection=True, export_apply=True,
                                      export_yup=True, export_image_format="JPEG", export_image_quality=88,
                                      export_extras=True)
            log("EXPORTED", f"{name}_{part}", len(sub), round((OUT / f"{name}_{part}.glb").stat().st_size / 1e6, 1), "MB")
elif MODE == "scene":
    name = ARGS[2]
    if os.environ.get("LINK"):          # 건물로 잇기: 문·개구부를 뚫고 필요 없는 부분을 지운 뒤 굽는다
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import building
        building.apply(os.environ["LINK"])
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
