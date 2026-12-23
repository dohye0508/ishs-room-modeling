"""참고 평면(ref/boxes.json: 벽·문·창·바닥·계단 상자)으로 건물 전체를 한 장면에 만든다.

  blender -b --factory-startup --python build_building.py -- <out.blend>

참고 좌표 (x, y=위, z) → Blender (x*S, -z*S, y*S). S 는 문 폭·높이로 맞춘 배율.
재질 이름은 "<구역>_<x 구간>_<재질>" 이라, 굽기가 구역·구간별로 표면을 나눠 굽는다.
구역: AV(시청각실) F1 ST(계단) F2 F3.
"""
import bpy, bmesh, json, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[sys.argv.index("--") + 1]
S = 2.45
CHUNK = 13.0
ZONE = {"AV": "AV", "1": "F1", "stair": "ST", "2": "F2", "3": "F3"}
BASE = {"AV": -0.71, "F1": 0.0, "F2": 1.71, "F3": 3.17}          # 층 바닥 높이(참고 단위)
CEIL = {"AV": 1.21, "F1": 1.21, "F2": 2.76, "F3": 4.21}          # 천장 높이(참고 단위)
BAND = {"F1": "#8fd0ea", "F2": "#b4dc4c", "F3": "#efcdbf", "AV": "#9fb0c4"}
BAND_H = 1.0 / S
CLOSED = ("ELEVATOR", "EPS", "SHAFT", "STORE")

boxes = json.load(open(os.path.join(HERE, "ref", "boxes.json"), encoding="utf-8"))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def rgb(h, a=1.0):
    h = h.lstrip("#")
    return tuple(pow(int(h[i:i + 2], 16) / 255, 2.2) for i in (0, 2, 4)) + (a,)


# ------------------------------------------------------------------ 재질
def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt, next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")


def obj_coords(nt):
    return nt.nodes.new("ShaderNodeTexCoord").outputs["Object"]


def mat_plain(name, col, rough=0.6, emit=0.0, alpha=1.0, metal=0.0):
    m, nt, b = new_mat(name)
    b.inputs["Base Color"].default_value = rgb(col)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = rgb(col)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND" if hasattr(m, "blend_method") else m.blend_method
    return m


def mat_paint(name, col):
    m, nt, b = new_mat(name)
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = 9.0
    n.inputs["Detail"].default_value = 3.0
    nt.links.new(obj_coords(nt), n.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = rgb(col)
    c = rgb(col)
    mix.inputs[2].default_value = (c[0] * 0.9, c[1] * 0.9, c[2] * 0.9, 1)
    nt.links.new(n.outputs["Fac"], mix.inputs[0])
    nt.links.new(mix.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    return m


def mat_terrazzo(name, base="#e4e2da", dark=False):
    m, nt, b = new_mat(name)
    co = obj_coords(nt)
    v = nt.nodes.new("ShaderNodeTexVoronoi")
    v.inputs["Scale"].default_value = 55.0
    nt.links.new(co, v.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    c = rgb(base)
    e[0].position, e[0].color = 0.0, (c[0] * 0.45, c[1] * 0.45, c[2] * 0.47, 1)
    e[1].position, e[1].color = 0.22, c
    nt.links.new(v.outputs["Distance"], ramp.inputs["Fac"])
    # 0.6 m 타일 줄눈
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(co, sep.inputs[0])
    lines = []
    for ax in ("X", "Y"):
        f = nt.nodes.new("ShaderNodeMath"); f.operation = "FRACT"
        d = nt.nodes.new("ShaderNodeMath"); d.operation = "DIVIDE"; d.inputs[1].default_value = 0.6
        nt.links.new(sep.outputs[ax], d.inputs[0]); nt.links.new(d.outputs[0], f.inputs[0])
        lt = nt.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = 0.012
        nt.links.new(f.outputs[0], lt.inputs[0]); lines.append(lt)
    mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
    nt.links.new(lines[0].outputs[0], mx.inputs[0]); nt.links.new(lines[1].outputs[0], mx.inputs[1])
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.inputs[2].default_value = (c[0] * 0.55, c[1] * 0.55, c[2] * 0.55, 1)
    nt.links.new(mx.outputs[0], mix.inputs[0]); nt.links.new(ramp.outputs["Color"], mix.inputs[1])
    nt.links.new(mix.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.32
    return m


def mat_ceiling(name):
    m, nt, b = new_mat(name)
    co = obj_coords(nt)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(co, sep.inputs[0])
    lines = []
    for ax in ("X", "Y"):
        f = nt.nodes.new("ShaderNodeMath"); f.operation = "FRACT"
        d = nt.nodes.new("ShaderNodeMath"); d.operation = "DIVIDE"; d.inputs[1].default_value = 0.6
        nt.links.new(sep.outputs[ax], d.inputs[0]); nt.links.new(d.outputs[0], f.inputs[0])
        lt = nt.nodes.new("ShaderNodeMath"); lt.operation = "LESS_THAN"; lt.inputs[1].default_value = 0.025
        nt.links.new(f.outputs[0], lt.inputs[0]); lines.append(lt)
    mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
    nt.links.new(lines[0].outputs[0], mx.inputs[0]); nt.links.new(lines[1].outputs[0], mx.inputs[1])
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 140.0
    nt.links.new(co, n.inputs["Vector"])
    speck = nt.nodes.new("ShaderNodeMixRGB")
    speck.inputs[1].default_value = rgb("#f1f1ec"); speck.inputs[2].default_value = rgb("#dcdcd4")
    nt.links.new(n.outputs["Fac"], speck.inputs[0])
    mix = nt.nodes.new("ShaderNodeMixRGB"); mix.inputs[2].default_value = rgb("#b9b9b2")
    nt.links.new(mx.outputs[0], mix.inputs[0]); nt.links.new(speck.outputs[0], mix.inputs[1])
    nt.links.new(mix.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.9
    return m


def mat_wood(name, col="#a9783c"):
    m, nt, b = new_mat(name)
    w = nt.nodes.new("ShaderNodeTexWave")
    w.inputs["Scale"].default_value = 3.0
    w.inputs["Distortion"].default_value = 6.0
    w.inputs["Detail"].default_value = 3.0
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (6, 6, 0.6)
    nt.links.new(obj_coords(nt), mp.inputs[0]); nt.links.new(mp.outputs[0], w.inputs["Vector"])
    mix = nt.nodes.new("ShaderNodeMixRGB")
    c = rgb(col)
    mix.inputs[1].default_value = c; mix.inputs[2].default_value = (c[0] * 0.7, c[1] * 0.66, c[2] * 0.6, 1)
    nt.links.new(w.outputs["Fac"], mix.inputs[0]); nt.links.new(mix.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.45
    return m


KINDS = {
    "floor": lambda n: mat_terrazzo(n),
    "floorAV": lambda n: mat_paint(n, "#3b4a66"),
    "stone": lambda n: mat_terrazzo(n, "#c9c8c2"),
    "wall": lambda n: mat_paint(n, "#f1f2ee"),
    "wallAV": lambda n: mat_paint(n, "#9fb0c4"),
    "ceiling": mat_ceiling,
    "wood": mat_wood,
    "frameDark": lambda n: mat_plain(n, "#3a2a22", 0.4),
    "steel": lambda n: mat_plain(n, "#b9bcc0", 0.3, metal=0.8),
    "padded": lambda n: mat_plain(n, "#27314f", 0.5),
    "glass": lambda n: mat_plain(n, "#10203a", 0.05, alpha=0.5),
    "led": lambda n: mat_plain(n, "#ffffff", 0.5, emit=6.0),
    "seat": lambda n: mat_plain(n, "#b3262b", 0.8),
    "desk": lambda n: mat_plain(n, "#ecebe6", 0.4),
    "sofa": lambda n: mat_plain(n, "#2c3d63", 0.8),
    "dark": lambda n: mat_plain(n, "#2b2b2e", 0.4),
    "plant": lambda n: mat_plain(n, "#3f7a3a", 0.8),
    "furn": lambda n: mat_wood(n, "#c9a36b"),
}
for z, col in BAND.items():
    KINDS["band" + z] = (lambda c: (lambda n: mat_paint(n, c)))(col)

meshes = {}        # 재질 이름 → bmesh


def add_box(zone, kind, lo, hi):
    """참고 좌표 상자를 해당 구역·재질 메시에 더한다."""
    x0, x1 = lo[0] * S, hi[0] * S
    y0, y1 = sorted((-lo[2] * S, -hi[2] * S))
    z0, z1 = lo[1] * S, hi[1] * S
    if x1 - x0 < 1e-4 or y1 - y0 < 1e-4 or z1 - z0 < 1e-4:
        return
    name = f"{zone}_{int(((x0 + x1) / 2 + 60) // CHUNK)}_{kind}"
    bm = meshes.get(name)
    if bm is None:
        bm = meshes[name] = bmesh.new()
    v = [bm.verts.new((x, y, z)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        bm.faces.new([v[i] for i in f])


def split_x(lo, hi, step=CHUNK / S):
    """큰 상자를 x 방향으로 잘라 구간별 텍스처에 나눠 담기게 한다."""
    x = lo[0]
    while x < hi[0] - 1e-6:
        nx = min(hi[0], (math.floor(x / step + 1e-6) + 1) * step)
        yield (x, lo[1], lo[2]), (nx, hi[1], hi[2])
        x = nx


def overlap2(a0, a1, b0, b1):
    return a0[0] < b1[0] and b0[0] < a1[0] and a0[2] < b1[2] and b0[2] < a1[2]


stair_voids = []
for b in boxes:
    if b["floor"] == "stair" and b["kind"] in ("stair", "floor"):
        B = b["box"]
        stair_voids.append(((B[0], B[2], B[4]), (B[1], B[3], B[5])))
    if b["kind"] == "stair" and str(b["floor"]) == "3":
        B = b["box"]
        stair_voids.append(((B[0], B[2], B[4]), (B[1], B[3], B[5])))

lights = []        # (x, y, z) Blender 좌표
count = {}
for b in boxes:
    zone = ZONE[str(b["floor"])]
    B = b["box"]
    lo, hi = (B[0], B[2], B[4]), (B[1], B[3], B[5])
    kind = b["kind"]
    count[kind] = count.get(kind, 0) + 1
    if kind == "floor":
        mat = "floorAV" if zone == "AV" and lo[1] < -0.3 else "stone" if zone == "ST" else "floor"
        for a, c in split_x(lo, hi):
            add_box(zone, mat, a, c)
        if zone in CEIL:                       # 천장 + 조명: 0.6 m 격자 2칸(약 1.2 m) 단위
            cy = CEIL[zone]
            step = 1.2 / S
            nx = max(1, round((hi[0] - lo[0]) / step)); nz = max(1, round((hi[2] - lo[2]) / step))
            sx, sz = (hi[0] - lo[0]) / nx, (hi[2] - lo[2]) / nz
            for i in range(nx):
                for j in range(nz):
                    a = (lo[0] + i * sx, cy, lo[2] + j * sz); c = (a[0] + sx, cy + 0.02, a[2] + sz)
                    if any(overlap2(a, c, v0, v1) and v1[1] > lo[1] + 0.1 for v0, v1 in stair_voids):
                        continue
                    add_box(zone, "ceiling", a, c)
                    if i % 3 == 1 and j % 3 == 1 or (nz < 3 and i % 3 == 1 and j == nz // 2) or (nx < 3 and j % 3 == 1 and i == nx // 2):
                        mx, mz = (a[0] + c[0]) / 2, (a[2] + c[2]) / 2
                        add_box(zone, "led", (mx - 0.24, cy - 0.006, mz - 0.06), (mx + 0.24, cy, mz + 0.06))
                        lights.append((mx * S, -mz * S, (cy - 0.03) * S))
    elif kind == "wall":
        if zone == "AV":
            add_box(zone, "wallAV", lo, hi)
        elif zone in BASE and abs(lo[1] - BASE[zone]) < 0.03 and hi[1] - lo[1] > BAND_H + 0.1:
            add_box(zone, "band" + zone, lo, (hi[0], lo[1] + BAND_H, hi[2]))
            add_box(zone, "wall", (lo[0], lo[1] + BAND_H, lo[2]), hi)
        else:
            add_box(zone, "wall", lo, hi)
    elif kind in ("window", "glass"):
        add_box(zone, "glass", lo, hi)
    elif kind == "stair":
        add_box(zone, "floorAV" if zone == "AV" else "stone", lo, hi)
        if zone == "ST" and b["name"].endswith(("01", "12", "24", "36", "48")):
            lights.append(((lo[0] + hi[0]) / 2 * S, -(lo[2] + hi[2]) / 2 * S, (hi[1] + 1.0) * S))
    elif kind == "object":
        n = b["name"].upper()
        mat = "seat" if "SEAT" in n else "desk" if "DESK" in n or "TABLE" in n else "sofa" if "SOFA" in n or "BENCH" in n \
            else "dark" if "TV" in n else "plant" if "PLANT" in n else "furn"
        add_box(zone, mat, lo, hi)
    elif kind == "door":
        n = b["name"].upper()
        closed = b.get("exit") or b.get("locked") or any(k in n for k in CLOSED)
        along_z = (hi[0] - lo[0]) < (hi[2] - lo[2])          # 문이 z 방향으로 뻗음(벽 법선이 x)
        fm = "frameDark" if zone in ("AV", "F1") else "wood"
        t, j = 0.03, 0.028                                   # 틀 두께(벽 밖으로), 문설주 폭
        if closed:
            add_box(zone, "steel" if ("ELEVATOR" in n or b.get("exit")) else "wood", lo, hi)
        if along_z:
            add_box(zone, fm, (lo[0] - t, lo[1], lo[2]), (hi[0] + t, hi[1], lo[2] + j))
            add_box(zone, fm, (lo[0] - t, lo[1], hi[2] - j), (hi[0] + t, hi[1], hi[2]))
            add_box(zone, fm, (lo[0] - t, hi[1] - j, lo[2]), (hi[0] + t, hi[1], hi[2]))
        else:
            add_box(zone, fm, (lo[0], lo[1], lo[2] - t), (lo[0] + j, hi[1], hi[2] + t))
            add_box(zone, fm, (hi[0] - j, lo[1], lo[2] - t), (hi[0], hi[1], hi[2] + t))
            add_box(zone, fm, (lo[0], hi[1] - j, lo[2] - t), (hi[0], hi[1], hi[2] + t))

# 계단실 뚜껑: 계단 묶음(서쪽·동쪽 끝)마다 맨 위에 천장과 등
for side in (lambda x: x < 3, lambda x: x >= 3):
    vs = [v for v in stair_voids if side(v[0][0])]
    if not vs:
        continue
    x0, x1 = min(v[0][0] for v in vs), max(v[1][0] for v in vs)
    z0, z1 = min(v[0][2] for v in vs), max(v[1][2] for v in vs)
    top = max(v[1][1] for v in vs) + 1.15
    add_box("ST", "ceiling", (x0, top, z0), (x1, top + 0.02, z1))
    lights.append(((x0 + x1) / 2 * S, -(z0 + z1) / 2 * S, (top - 0.05) * S))

for name, bm in meshes.items():
    kind = name.split("_", 2)[2]
    me = bpy.data.meshes.new(name)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    me.materials.append(KINDS[kind](name))

for i, (x, y, z) in enumerate(lights):
    ld = bpy.data.lights.new(f"L{i}", "AREA")
    ld.energy, ld.size = 26.0, 0.9
    ld.color = (1.0, 0.97, 0.92)
    ob = bpy.data.objects.new(f"L{i}", ld)
    ob.location = (x, y, z)
    scene.collection.objects.link(ob)


def camera(name, loc, tgt, lens=16):
    cd = bpy.data.cameras.new(name); cd.lens = lens
    c = bpy.data.objects.new(name, cd); scene.collection.objects.link(c)
    c.location = loc
    c.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return c


E = 1.55
F2z, F3z = BASE["F2"] * S, BASE["F3"] * S
camera("Cam_Lobby", (0.5, 1.0, E), (8.4, 6.0, 1.3))
camera("Cam_LobbyWest", (2.5, 2.5, E), (-12, 2.9, 1.3))
camera("Cam_Stair", (-16.9, 2.9, E), (-18.5, 8.0, 2.6))
camera("Cam_F2", (-10.0, 3.0, F2z + E), (25, 3.0, F2z + 1.2))
camera("Cam_F3", (28.0, 3.2, F3z + E), (-10, 3.2, F3z + 1.2))
camera("Cam_AV", (10.0, 3.0, E), (26, 3.0, -1.0))
scene.camera = bpy.data.objects["Cam_Lobby"]

w = bpy.data.worlds.new("World"); w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.03, 0.05, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
scene.world = w
scene.render.engine = "CYCLES"
scene.view_settings.view_transform = "Standard"
scene["start"] = [2.45, 2.45, -90]
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("BUILDING", {"boxes": len(boxes), "meshes": len(meshes), "lights": len(lights), "kinds": count})
