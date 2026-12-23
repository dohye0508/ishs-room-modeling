"""공간들을 한 건물로 잇는 배치표.

각 공간은 자기 좌표로 따로 만들고 굽는다. 여기서는
  PLACE   : 공간을 건물 좌표로 옮기는 값 (회전°, x, y, z)  — 건물 좌표 = 로비 좌표
  PORTALS : 건물 좌표의 상자. 걸친 벽·문짝을 뚫어 사람이 지나가게 한다
  REMOVE  : 공간에서 지울 물체(묶음 이름 또는 물체 이름, fnmatch)
  CLIP    : 공간 좌표 상자. 이 안만 남긴다(계단실에서 계단통만 쓰기 위함)
  LIGHTS  : 공간 좌표에 더할 면광원 (x, y, z, W, 크기)
을 정한다. bake_glb.py 가 LINK=<공간> 환경변수로 apply() 를 부른 뒤 굽고,
make_spaces.py 가 PLACE 를 viewer/spaces.js 로 넘겨 뷰어가 한 장면에 배치한다.
Blender 없이도 import 된다(배치표만 쓸 때).
"""
import math
from fnmatch import fnmatch

FLOOR = 3.6   # 층고

# 공간: (회전°, tx, ty, tz, 원본 blend 이름)
PLACE = {
    "lobby":      (0,    0.0,    0.0,    0.0),
    "auditorium": (90,   36.2,  -7.4,   -1.2),   # 뒤쪽 문 2조가 로비 동쪽 누빔문 2조와 겹친다
    "corridor1f": (180,  8.8,   -2.4,    0.0),   # 홀 서쪽 개구부 = 로비 남쪽 통로의 서쪽 벽
    "shaft":      (180,  6.5,   -4.05,   0.0),   # 계단통(1→2층). 2→3층은 같은 것을 한 층 위에 한 번 더 놓는다
    "corridor2f": (180,  35.8,  -4.2,    FLOOR),
    "classroom":  (0,    9.1,   -14.335, FLOOR),
    "studyhall":  (180,  29.65,  5.035,  FLOOR),
    "corridor3f": (180,  44.8,  -4.2,    2 * FLOOR),
    "lecture3f":  (180,  29.85,  5.035,  2 * FLOOR),
    "seminar3f":  (-90,  21.85, -7.135,  2 * FLOOR),
}
SOURCE = {"shaft": "stairwell"}                      # 공간 → 원본 .blend 이름
INSTANCES = {"shaft": [(0, 0, 0), (0, 0, FLOOR)]}    # 같은 GLB 를 더 놓는 곳(추가 이동)

SX0, SX1, SY = 3.1, 6.5, -7.05      # 계단통 입구(건물 좌표): x 범위와 홀 쪽 벽 선


def _door(x, y, z, along="x", w=1.0, h=2.08, t=0.7):
    """문 하나 크기의 상자. along: 벽이 뻗은 방향."""
    if along == "x":
        return ((x - w / 2, y - t / 2, z + 0.012), (x + w / 2, y + t / 2, z + h))
    return ((x - t / 2, y - w / 2, z + 0.012), (x + t / 2, y + w / 2, z + h))


# (상자, 뚫을 공간들)
PORTALS = [
    (_door(12.15, 5.6, 0, "y", w=1.72, h=2.25, t=0.9), ("lobby", "auditorium")),
    (_door(12.15, -2.8, 0, "y", w=1.72, h=2.25, t=0.9), ("lobby", "auditorium")),
    (_door(8.88, -3.6, 0, "y", w=2.2, h=2.3, t=0.8), ("lobby", "corridor1f")),
    (((SX0 + 0.05, SY - 0.25, 0.012), (SX1 - 0.05, SY + 0.3, 2.4)), ("corridor1f",)),
    (((SX0 + 0.05, SY - 0.25, FLOOR + 0.012), (SX1 - 0.05, SY + 0.3, FLOOR + 2.4)), ("corridor2f",)),
    (((SX0 + 0.05, SY - 0.25, 2 * FLOOR + 0.012), (SX1 - 0.05, SY + 0.3, 2 * FLOOR + 2.4)), ("corridor3f",)),
    (_door(9.9, -7.1, FLOOR), ("classroom", "corridor2f")),
    (_door(28.8, -4.1, FLOOR), ("studyhall", "corridor2f")),
    (_door(29.0, -4.1, 2 * FLOOR), ("lecture3f", "corridor3f")),
    (_door(25.6, -7.1, 2 * FLOOR), ("seminar3f", "corridor3f")),
]

REMOVE = {
    "shaft": ["W_under*", "Ceiling*"],
    "corridor2f": ["*stair_block*", "*stair_band*", "BoardHall*", "DoorHall*"],
    "corridor3f": ["Elevator*", "HydrantHall*"],
}
CLIP = {"shaft": ((-0.2, 2.96, 0.004), (3.6, 7.8, FLOOR))}
# 조명이 너무 세게 잡힌 공간의 노출 보정(스톱). 렌더와 굽기에 같이 쓴다. 키는 .blend 이름
EXPOSURE = {"stairwell": -1.7, "shaft": -1.0, "lecture3f": -1.25, "corridor1f": -1.0, "studyhall": -1.0, "corridor3f": -0.9,
            "classroom": -0.55, "corridor2f": -0.3}
LIGHTS = {"shaft": [(1.7, 4.4, 3.5, 110, 1.2), (1.7, 6.8, 3.5, 90, 1.2)]}


def to_local(space, p):
    rot, tx, ty, tz = PLACE[space]
    a = math.radians(-rot)
    x, y = p[0] - tx, p[1] - ty
    return (x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), p[2] - tz)


def local_box(space, box):
    a, b = to_local(space, box[0]), to_local(space, box[1])
    return tuple(min(a[i], b[i]) for i in range(3)), tuple(max(a[i], b[i]) for i in range(3))


# ----------------------------------------------------------------- Blender 쪽
def _bbox(o):
    from mathutils import Vector
    cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return [min(c[i] for c in cs) for i in range(3)], [max(c[i] for c in cs) for i in range(3)]


def _overlap(lo, hi, box):
    v, own = 1.0, 1.0
    for i in range(3):
        d = min(hi[i], box[1][i]) - max(lo[i], box[0][i])
        if d <= 0:
            return 0.0
        v *= d
        own *= max(hi[i] - lo[i], 1e-4)
    return v / own


def _cutter(bpy, box, name):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        for i in range(3):
            v.co[i] = box[0][i] if v.co[i] < 0 else box[1][i]
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _boolean(bpy, o, cutter, op):
    if o.data.users > 1:
        o.data = o.data.copy()
    m = o.modifiers.new("link", "BOOLEAN")
    m.operation, m.object, m.solver = op, cutter, "EXACT"
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    try:
        bpy.ops.object.modifier_apply(modifier=m.name)
    except Exception as e:
        print("LINK boolean failed", o.name, e)
        o.modifiers.remove(m)


def apply(space):
    """열려 있는 장면(공간 하나)에 연결 처리를 한다."""
    import bpy
    stat = {"removed": 0, "cut": 0, "clipped": 0}
    meshes = lambda: [o for o in bpy.context.scene.objects if o.type == "MESH"]

    def drop(o):
        bpy.data.objects.remove(o, do_unlink=True)
        stat["removed"] += 1

    for o in list(bpy.context.scene.objects):
        names = [o.name] + ([o.parent.name] if o.parent else [])
        if o.type in {"MESH", "FONT", "LIGHT"} and any(fnmatch(n, pat) for n in names for pat in REMOVE.get(space, [])):
            drop(o)

    if space in CLIP:
        box = CLIP[space]
        cutter = _cutter(bpy, box, "_clip")
        for o in list(bpy.context.scene.objects):
            if o is cutter:
                continue
            if o.type == "LIGHT":
                p = o.matrix_world.translation
                if not all(box[0][i] <= p[i] <= box[1][i] for i in range(3)):
                    drop(o)
            elif o.type == "MESH":
                f = _overlap(*_bbox(o), box)
                if f < 0.02:
                    drop(o)
                elif f < 0.999:
                    _boolean(bpy, o, cutter, "INTERSECT"); stat["clipped"] += 1
        bpy.data.objects.remove(cutter, do_unlink=True)

    for gbox, spaces in PORTALS:
        if space not in spaces:
            continue
        box = local_box(space, gbox)
        cutter = _cutter(bpy, box, "_cut")
        for o in meshes():
            if o is cutter:
                continue
            f = _overlap(*_bbox(o), box)
            if f >= 0.9:
                drop(o)
            elif f > 0:
                _boolean(bpy, o, cutter, "DIFFERENCE"); stat["cut"] += 1
        bpy.data.objects.remove(cutter, do_unlink=True)

    for o in meshes():                      # 다 잘려 나가 빈 물체
        if len(o.data.polygons) == 0:
            drop(o)

    for i, (x, y, z, power, size) in enumerate(LIGHTS.get(space, [])):
        ld = bpy.data.lights.new(f"link_light{i}", "AREA")
        ld.energy, ld.size = power, size
        ob = bpy.data.objects.new(f"link_light{i}", ld)
        ob.location = (x, y, z)
        bpy.context.scene.collection.objects.link(ob)
    print("LINK", space, stat)
    return stat
