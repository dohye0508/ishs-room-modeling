# 합친 건물용 도구. kit.py(EX-CAD 부품 함수) 위에 재질 이름 규칙·벽·문·충돌 상자를 얹는다.
# 재질 이름 = "종류|색|값"  (종류: 뷰어가 무늬를 고르는 이름, 값: 발광 세기나 투명도)
import json
import math

import bpy
from mathutils import Matrix, Vector

import kit as k
from kit import R, C, PL, METAL, asm, place, box, plate, cyl, part, thru, text, camera  # noqa: F401

KINDS = {"WOOD": "wood", "BRUSHED_METAL": "metal", "FABRIC": "fabric"}
TX = {"paint": "paint", "leather": "leather", "fabric": "fabric", "wood": "wood", "brushed": "metal", "vinyl": "vinyl",
      "terrazzo": "floor", "lobby_floor": "floor", "terrazzo_dark": "dark", "lobby_patch": "dark",
      "ceiling_tile": "ceil", "stone_white": "stone", "granite_black": "granite", "plastic": "plain"}
MATS = {}
IMG_MEAN = {n: v["mean"] for n, v in json.loads((__import__("pathlib").Path(__file__).parent / "viewer/assets/tex/patterns.json").read_text(encoding="utf-8")).items() if v.get("image")}


def mat(kind, col, val=None):
    name = f"{kind}|{col.lstrip('#').lower()}" + (f"|{val:g}" if val is not None else "")
    m = MATS.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        c = (*IMG_MEAN.get(col, (.5, .5, .5)), 1) if kind == "img" and col not in ("exit", "info", "poster") else (*k.lin({"exit": "#39c79a", "info": "#3a3a3c", "poster": "#c9dce0"}.get(col, col) if kind == "img" else col), 1)
        b.inputs["Base Color"].default_value = c
        b.inputs["Roughness"].default_value = {"floor": 0.25, "dark": 0.3, "metal": 0.35, "glass": 0.05}.get(kind, 0.7)
        b.inputs["Specular IOR Level"].default_value = 0.0 if kind not in ("floor", "dark", "metal", "glass") else 0.5
        if kind == "metal":
            b.inputs["Metallic"].default_value = 0.0        # 조명 계산에서는 확산면으로 본다
        if kind == "emit":
            b.inputs["Emission Color"].default_value = c
            b.inputs["Emission Strength"].default_value = val or 1.0
        if kind == "clear":                                  # 비치는 유리
            b.inputs["Alpha"].default_value = val or 0.3
        MATS[name] = m
    return m


def finish(obj, fin="PLASTIC", col="#ffffff", rough=None, metal=None, emit=None, alpha=None):
    kind = KINDS.get(fin, "plain")
    if metal and metal > 0.5:
        kind = "metal"
    val = None
    if emit:
        kind, val = "emit", emit
    elif alpha is not None:
        kind, val = "clear", alpha
    obj.data.materials.clear()
    obj.data.materials.append(mat(kind, col, val))


def tx(obj, kind, axis=None, scale=1.0):
    if obj is None:
        return obj
    old = obj.data.materials[0].name.split("|")
    if old[0] in ("emit", "clear"):
        return obj
    obj.data.materials[0] = mat(TX.get(kind, kind), "#" + old[1])
    return obj


k.finish, k.tx, k.quilt = finish, tx, (lambda o, *a, **b: o)

ZONE = ["lobby"]
SOLID = []     # 충돌 상자 [x0,y0,z0,x1,y1,z1]
DOORS = []
PROBES = []    # 사람이 서서 볼 수 있는 자리(안 보이는 면을 버릴 때 씀)


def root(name, zone=None, loc=(0, 0, 0), rz=0.0):
    e = place(asm(name), loc, rz)
    e["zone"] = zone or ZONE[0]
    return e


def solid(x0, y0, z0, x1, y1, z1):
    SOLID.append([round(v, 3) for v in (min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1))])


def solid_of(e, pad=0.0, zmax=None):
    """어셈블리 전체를 감싸는 상자를 충돌 상자로 등록"""
    bpy.context.view_layer.update()
    lo, hi = [1e9] * 3, [-1e9] * 3
    todo = list(e.children) + ([e] if e.type != "EMPTY" else [])
    while todo:
        o = todo.pop()
        todo += list(o.children)
        if o.type == "EMPTY":
            continue
        for c in o.bound_box:
            p = o.matrix_world @ Vector(c)
            for i in range(3):
                lo[i], hi[i] = min(lo[i], p[i]), max(hi[i], p[i])
    solid(lo[0] - pad, lo[1] - pad, lo[2], hi[0] + pad, hi[1] + pad, min(hi[2], zmax) if zmax else hi[2])


def probes(x0, x1, y0, y1, z, step=1.2, hs=(0.35, 1.5, 2.2)):
    nx, ny = max(1, int((x1 - x0) / step)), max(1, int((y1 - y0) / step))
    for i in range(nx):
        for j in range(ny):
            for h in hs:
                PROBES.append((round(x0 + (i + .5) * (x1 - x0) / nx, 2), round(y0 + (j + .5) * (y1 - y0) / ny, 2), z + h))


def bx(a, name, x0, x1, y0, y1, z0, z1, kind=None, col="#ffffff", sol=False, **kw):
    """세계 좌표 상자"""
    o = box(a, name, (x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, z0), col=col, **(kw or PL))
    if kind:
        tx(o, kind)
    if sol:
        solid(x0, y0, z0, x1, y1, z1)
    return o


def poly(pts):
    return [{"type": "LINE", "start": list(pts[i]), "end": list(pts[(i + 1) % len(pts)])} for i in range(len(pts))]


def slab_poly(a, name, axis, c0, t, pts, kind="paint", col="#ffffff", **kw):
    """axis='x': (x,z) 다각형을 y=c0 에서 +Y 로 t 만큼. axis='y': (y,z) 다각형을 x=c0 에서 +X 로 t 만큼."""
    pl, loc = ("XZ", (0, c0, 0)) if axis == "x" else ("YZ", (c0, 0, 0))
    o = part(a, name, poly(pts), t, loc=loc, plane=pl, col=col, **(kw or PL))
    return tx(o, kind) if kind else o


def sheet(a, name, axis, c0, t, a0, a1, z0, z1, ops=(), kind="paint", col="#ffffff", **kw):
    """벽과 나란한 판(구멍 포함). ops = [(a0,a1,z0,z1)]"""
    pl, loc = ("XZ", (0, c0, 0)) if axis == "x" else ("YZ", (c0, 0, 0))
    hs = []
    for p0, p1, q0, q1 in ops:
        p0, p1, q0, q1 = max(p0, a0 - .05), min(p1, a1 + .05), max(q0, z0 - .05), min(q1, z1 + .05)
        if p1 - p0 > 1e-3 and q1 - q0 > 1e-3 and p0 < a1 and p1 > a0 and q0 < z1 and q1 > z0:
            hs.append(R(p1 - p0, q1 - q0, ((p0 + p1) / 2, (q0 + q1) / 2)))
    cuts = [{"plane": pl, "shapes": [h], "offset": -0.02, "depth": t + 0.04} for h in hs]
    o = part(a, name, [R(a1 - a0, z1 - z0, ((a0 + a1) / 2, (z0 + z1) / 2))], t, loc=loc, plane=pl, col=col, cuts=cuts,
             **(kw or PL))
    return tx(o, kind) if kind else o


SKIN, SKIRT, BLACK = 0.004, 0.012, "#1b1c1e"


def wall(a, axis, c, u, z, ops=(), neg=None, pos=None, skirt=(True, True), core="#eceae4", skirt_z=None, col=True):
    """축 정렬 벽. axis='x' 면 x 방향으로 뻗고 y 가 c=(c0,c1). neg/pos = 작은/큰 좌표 쪽 마감:
    색 하나 또는 (띠 높이, 띠 색, 위 색). None 이면 보이지 않는 면."""
    (c0, c1), (u0, u1), (z0, z1) = c, u, z
    sheet(a, "core", axis, c0, c1 - c0, u0, u1, z0, z1, ops, "paint", core)
    for side, f, sk in ((0, neg, skirt[0]), (1, pos, skirt[1])):
        if f is None:
            continue
        cc = (c0 - SKIN) if side == 0 else c1
        if isinstance(f, str):
            sheet(a, "skin", axis, cc, SKIN, u0, u1, z0, z1, ops, "paint", f)
        else:
            bh, bcol, ucol = f
            sheet(a, "band", axis, cc, SKIN, u0, u1, z0, z0 + bh, ops, "paint", bcol)
            sheet(a, "skin", axis, cc, SKIN, u0, u1, z0 + bh, z1, ops, "paint", ucol)
        if sk:
            sc = (c0 - SKIRT) if side == 0 else c1
            sheet(a, "skirt", axis, sc, SKIRT, u0, u1, z0, z0 + 0.09, ops, "plain", BLACK)
            sheet(a, "toptrim", axis, sc, SKIRT, u0, u1, z1 - 0.022, z1, [(*o[:2], z1 - .05, z1 + .05) for o in ops if o[3] > z1], "plain", "#35373a")
    if col:                                                     # 충돌: 구멍을 피해 상자로 쪼갠다
        cutsu = sorted({u0, u1, *[min(max(v, u0), u1) for o in ops for v in o[:2]]})
        for p0, p1 in zip(cutsu, cutsu[1:]):
            if p1 - p0 < 1e-3:
                continue
            m = (p0 + p1) / 2
            holes = sorted((o[2], o[3]) for o in ops if o[0] < m < o[1])
            zc = z0
            for q0, q1 in holes + [(z1, z1)]:
                if q0 - zc > 0.02:
                    solid(*((p0, c0, zc, p1, c1, q0) if axis == "x" else (c0, p0, zc, c1, p1, q0)))
                zc = max(zc, q1)


# 복도에서 볼 때 손잡이가 왼쪽 / 오른쪽인 홑문(본관 1~3층 영상에서 문마다 확인)
HAND = {**{f"D{n}": "L" for n in "1_ELECTRON 1_MATH_ABEL_1 1_MATH_ABEL_2 1_MATH_OFFICE 1_PRINT 1_STAFF_3 1_STAFF_1 1_ADMIN_2 1_ADMIN_1 1_GUARD 1_NEW_1 2_PREP_2 2_OFFICE 2_PREP_1 2_LAB1_2 2_REST_F 2_1_1_A 2_1_2_A 2_1_3_A 2_1_4_A 2_STAFF_1 3_2_b 3_2_d 3_x3 3_2_f 3_2_h".split()},
        **{f"D{n}": "R" for n in "1_WORKSHOP 1_COMMITTEE_1 1_COMMITTEE_2 1_STAFF_2 1_STAFF_4 1_PRINCIPAL 1_ADMIN_3 2_REST_M 2_ROCK 2_POLAR 2_1_1_B 2_1_2_B 2_1_3_B 2_1_4_B 2_BROADCAST 3_STUDIO 3_2_a 3_2_c 3_2_e 3_2_g".split()}}


def door(kind, axis, c, u, z0, h, leaves=1, hinge=0, locked=False, thick=0.045, build=None, name=None):
    """여닫는 문. axis = 문이 뻗은 방향, c = 문 두께 중심 좌표, u=(u0,u1) 문짝이 채우는 구간.
    build(어셈블리, 폭, 높이) 는 문짝을 만든다: 경첩이 원점, +X 로 폭, 두께는 Y 중심, 바닥 z=0."""
    did = name or f"d{len(DOORS)}"
    if did in HAND and leaves == 1 and axis == "x":
        hinge = int((HAND[did] == "R") == (c < 0))                      # 과학실 쪽(y<0)은 -y를 보니 오른쪽이 -x
    u0, u1 = u
    w = (u1 - u0) / leaves
    out = []
    for i in range(leaves):
        left = (hinge == 0) if leaves == 1 else (i == 0)
        hu = u0 if left else u1
        pos = (hu, c, z0) if axis == "x" else (c, hu, z0)
        rz = {("x", True): 0, ("x", False): 180, ("y", True): 90, ("y", False): -90}[(axis, left)]
        e = root(f"{did}_{i}", loc=pos, rz=rz)
        e["leaf"] = f"{did}_{i}"
        build(e, w - 0.004, h)
        out.append({"node": f"{did}_{i}", "hinge": [round(v, 4) for v in pos], "rz": rz, "w": round(w, 4)})
    mid = (u0 + u1) / 2
    DOORS.append({"id": did, "kind": kind, "c": [round(v, 3) for v in ((mid, c, z0) if axis == "x" else (c, mid, z0))],
                  "w": round(u1 - u0, 3), "h": h, "t": thick, "along": axis, "leaves": out, "locked": bool(locked)})
    return DOORS[-1]


def tube(a, name, p0, p1, r=0.02, **kw):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    e = d.to_track_quat("Z", "Y").to_euler("XYZ")
    return part(a, name, [C(r)], d.length, loc=tuple(p0), rot=tuple(math.degrees(v) for v in e), **kw)


LAMPS = []


def lamp(name, loc, power, sx=1.2, sy=0.3, up=False, color=(1.0, 1.0, 1.0)):
    d = bpy.data.lights.new(name, "AREA")
    d.shape, d.size, d.size_y, d.energy, d.color = "RECTANGLE", sx, sy, power, color
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    if up:
        o.rotation_euler = (math.pi, 0, 0)
    LAMPS.append(o)
    return o


def led(a, x, y, zc, power=60, along="x", w=1.2, d=0.3):
    """천장 매입 LED 판 등 (테두리 + 발광판) 과 조명"""
    sx, sy = (w, d) if along == "x" else (d, w)
    bx(a, "led_rim", x - sx / 2 - .025, x + sx / 2 + .025, y - sy / 2 - .025, y + sy / 2 + .025, zc - 0.014, zc, None,
       "#d9dcdd")
    bx(a, "led", x - sx / 2, x + sx / 2, y - sy / 2, y + sy / 2, zc - 0.018, zc - 0.013, None, "#ffffff", emit=3.0,
       fin="PLASTIC")
    if power:
        lamp("L", (x, y, zc - 0.03), power, sx, sy)


def save(path, **extra):
    data = dict(solid=SOLID, doors=DOORS, probes=PROBES, **extra)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
