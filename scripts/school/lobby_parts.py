# 로비 소품 함수 (build_lobby.py 에서 옮김)
import math
import kit
from kit import *
from kit import tx as _tx
H = 2.84
LIME, NAVY = "#b5c832", "#1d2a4a"
SOFA_L, SOFA_N = "#a2ac40", "#2b4353"


def tx(o, kind, **kw):
    return kit.tx(o, kind, **kw)


def column(a, s=0.7):
    tx(box(a, "shaft", (s, s, H), (0, 0, 0), col="#84d6cc", rough=0.6, **PL), "paint")
    box(a, "base", (s + 0.012, s + 0.012, 0.1), (0, 0, 0), col=BLACK, **PL)
    box(a, "cap", (s + 0.012, s + 0.012, 0.03), (0, 0, H - 0.03), col="#3a3d3f", **PL)


def sofa(a, half_deg):
    """원점 = 원탁 중심. 부채꼴 소파(v01 1~5초를 보고 다시 만듦): 연두 등받이 껍데기 + 남색 앉는 덩어리 + 가는 쇠다리. 등받이 82 cm, 앉는 높이 44 cm"""
    L = 3.0

    def wedge(a0, a1):
        p0, p1 = [[L * math.sin(math.radians(q)), L * math.cos(math.radians(q))] for q in (a0, a1)]
        return [{"type": "LINE", "start": [0, 0], "end": p0}, {"type": "LINE", "start": p0, "end": p1}, {"type": "LINE", "start": p1, "end": [0, 0]}]

    def sector(name, r0, r1, z0, h, col, fillet=.02, m=0.0):
        return tx(part(a, name, [C(r1), C(r0)], h, loc=(0, 0, z0), fillet=fillet, col=col, fin="PLASTIC", rough=.5,
                       cuts=[{"shapes": wedge(-half_deg + m, half_deg - m), "offset": -.02, "depth": h + .04, "op": "INTERSECT"}]), "hide")

    sector("back", 1.335, 1.475, .13, .69, SOFA_L, fillet=.045)
    sector("lip", 1.318, 1.345, .40, .385, SOFA_L, fillet=.012, m=1.2)                    # 등받이 안쪽 도톰한 면
    sector("block", .80, 1.345, .13, .235, SOFA_N, fillet=.012, m=.5)
    sector("seat", .785, 1.33, .368, .075, SOFA_N, fillet=.028, m=.2)                    # 앉는 방석: 앞으로 조금 나옴
    for q in (-half_deg + 5, 0, half_deg - 5):
        for r in (.88, 1.40):
            x, y = r * math.sin(math.radians(q)), r * math.cos(math.radians(q)); cyl(a, "foot", .013, .125, (x, y, .008), "Z", col="#b9bcbd", **METAL); cyl(a, "pad", .019, .010, (x, y, 0), "Z", col="#2a2b2d", **PL)


def round_table(a):
    """흰 원탁: 얇은 상판 + 아래로 벌어진 다리 세 개"""
    import bpy
    from mathutils import Vector
    tx(cyl(a, "top", .41, .024, (0, 0, .446), "Z", col="#f3f2ee", rough=.15, fillet=.008, **PL), "stone_white")
    cyl(a, "under", .20, .014, (0, 0, .432), "Z", col="#c9cbcb", **METAL)
    for q in (80, 200, 320):
        c, s = math.cos(math.radians(q)), math.sin(math.radians(q)); p, u = Vector((.17 * c, .17 * s, .435)), Vector((.33 * c, .33 * s, .004)); d = p - u
        o = cyl(a, "leg", .014, d.length, (0, 0, 0), "Z", col="#c4c6c5", **METAL); o.rotation_mode = "QUATERNION"; o.rotation_quaternion = d.to_track_quat("Z", "Y"); o.location = u


def plaque(a):
    plate(a, "board", 0.95, 0.3, 0.035, col="#8a5a2b", fin="WOOD", rough=0.5, fillet=0.006)
    plate(a, "border", 0, 0, 0.006, y=-0.035, col="#6b4220", fin="WOOD", rough=0.5,
          shapes=[R(0.91, 0.26), R(0.87, 0.22)])
    plate(a, "inset", 0.87, 0.22, 0.002, y=-0.035, col="#7a4d25", fin="WOOD", rough=0.55)


def tv_stand(a):
    """원점 = 바닥 중심, 화면은 -Y를 향함."""
    D = dict(fin="PLASTIC", col="#17181a", rough=0.35)
    plate(a, "screen_body", 1.9, 1.1, 0.045, y=0.0, z=1.4, fillet=0.006, **D)
    plate(a, "bezel", 0, 0, 0.004, y=-0.045, z=1.4, col="#0d0e10", rough=0.25, **PL,
          shapes=[R(1.9, 1.1), R(1.872, 1.066)])
    plate(a, "screen", 1.872, 1.066, 0.002, y=-0.045, z=1.4, col="#050608", rough=0.02, **PL)
    plate(a, "logo", 0.07, 0.012, 0.001, y=-0.049, z=0.862, col="#9a9c9f", **METAL)
    for sx in (-1, 1):
        box(a, "post", (0.06, 0.04, 1.45), (sx * 0.22, 0.07, 0.1), **D)
        box(a, "foot", (0.07, 0.85, 0.045), (sx * 0.5, 0.02, 0.075), fillet=0.01, **D)
        for sy in (-1, 1):
            cyl(a, "wheel", 0.037, 0.03, (sx * 0.5 - 0.015, 0.02 + sy * 0.39, 0.037), "X", col="#1f2022", fin="RUBBER")
            box(a, "caster", (0.04, 0.05, 0.03), (sx * 0.5, 0.02 + sy * 0.39, 0.06), col="#2a2b2d", **PL)
    box(a, "crossbar", (1.06, 0.07, 0.045), (0, 0.07, 0.075), **D)
    box(a, "spine", (0.5, 0.02, 0.9), (0, 0.06, 0.6), **D)
    box(a, "shelf", (0.62, 0.32, 0.018), (0, 0.0, 0.62), fillet=0.004, **D)
    box(a, "bracket", (0.8, 0.03, 0.45), (0, 0.045, 1.18), **D)
    box(a, "settop", (0.22, 0.18, 0.04), (0.1, 0.0, 0.638), col="#232528", **PL)
    cyl(a, "cable", 0.006, 0.5, (0.16, 0.085, 0.12), "Z", col="#0c0c0d", fin="RUBBER")


def wall_plate(a):
    plate(a, "plate", 0.17, 0.26, 0.006, col="#8f8a80", rough=0.25, fillet=0.0015, **METAL)
    plate(a, "sockets", 0, 0, 0.002, y=-0.006, col="#2c2d2f", **PL,
          shapes=[C(0.02, (0, 0.07)), C(0.02, (0, 0.0)), R(0.03, 0.02, (0, -0.075))])
    plate(a, "screws", 0, 0, 0.001, y=-0.006, col="#8d9093", **METAL,
          shapes=[C(0.004, (sx * 0.07, sz * 0.115)) for sx in (-1, 1) for sz in (-1, 1)])


def planter(a):
    cyl(a, "pot", 0.2, 0.42, (0, 0, 0), "Z", col="#e9e7e0", rough=0.5, fillet=0.02, **PL)
    cyl(a, "soil", 0.18, 0.01, (0, 0, 0.415), "Z", col="#3b2a1c", rough=0.9, **PL)
    cyl(a, "trunk", 0.018, 1.0, (0, 0, 0.42), "Z", col="#5d4a2e", fin="WOOD")
    leaf = [{"type": "SLOT", "length": 0.42, "width": 0.2, "center": [0.24, 0]}]
    leaf = [{"type": "SLOT", "length": 0.36, "width": 0.2, "center": [0.2, 0]}]
    for i in range(22):
        z = 0.7 + (i * 0.37) % 0.78
        part(a, "leaf", leaf, 0.004, loc=(0, 0, z), rot=(12, -40 + (i * 17) % 50, i * 137.5), col="#2f7d3a",
             rough=0.45, **PL)

