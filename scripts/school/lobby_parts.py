# 로비 소품 함수 (build_lobby.py 에서 옮김)
import math
import kit
from kit import *
from kit import tx as _tx
H = 2.84
LIME, NAVY = "#b5c832", "#1d2a4a"


def tx(o, kind, **kw):
    return kit.tx(o, kind, **kw)


def column(a, s=0.7):
    tx(box(a, "shaft", (s, s, H), (0, 0, 0), col="#84d6cc", rough=0.6, **PL), "paint")
    box(a, "base", (s + 0.012, s + 0.012, 0.1), (0, 0, 0), col=BLACK, **PL)
    box(a, "cap", (s + 0.012, s + 0.012, 0.03), (0, 0, H - 0.03), col="#3a3d3f", **PL)


def sofa(a, half_deg):
    """원점 = 원탁 중심. 소파는 +Y 쪽에 놓이고 안쪽(-Y)을 향한다. 부채꼴 호 형태."""
    L = 3.0

    def wedge(a0, a1):
        p0 = [L * math.sin(math.radians(a0)), L * math.cos(math.radians(a0))]
        p1 = [L * math.sin(math.radians(a1)), L * math.cos(math.radians(a1))]
        return [{"type": "LINE", "start": [0, 0], "end": p0}, {"type": "LINE", "start": p0, "end": p1},
                {"type": "LINE", "start": p1, "end": [0, 0]}]

    def sector(name, r0, r1, z0, h, col, fin="FABRIC", fillet=0.02, a0=None, a1=None):
        a0 = -half_deg if a0 is None else a0
        a1 = half_deg if a1 is None else a1
        return part(a, name, [C(r1), C(r0)], h, loc=(0, 0, z0), fillet=fillet, col=col, fin=fin, rough=0.8,
                    cuts=[{"shapes": wedge(a0, a1), "offset": -0.02, "depth": h + 0.04, "op": "INTERSECT"}])

    arm = 5.5
    sector("plinth", 0.86, 1.43, 0.0, 0.07, "#141516", "PLASTIC", 0)
    sector("shell", 0.80, 1.48, 0.07, 0.22, LIME, fillet=0.03)
    sector("back", 1.30, 1.48, 0.27, 0.50, LIME, fillet=0.04)
    for a0, a1 in ((-half_deg, -half_deg + arm), (half_deg - arm, half_deg)):
        sector("arm", 0.785, 1.488, 0.275, 0.30, LIME, fillet=0.04, a0=a0 - (.7 if a0 < 0 else 0), a1=a1 + (.7 if a0 > 0 else 0))   # 등받이·몸통보다 조금 튀어나와 면이 겹치지 않는다
    inner = half_deg - arm - 0.6
    n = 3 if half_deg > 36 else 2
    step = 2 * inner / n
    for i in range(n):
        a0, a1 = -inner + i * step + 0.5, -inner + (i + 1) * step - 0.5
        sector("seat", 0.79, 1.24, 0.27, 0.17, NAVY, fillet=0.035, a0=a0, a1=a1)
        sector("back_pad", 1.2, 1.32, 0.42, 0.31, NAVY, fillet=0.03, a0=a0, a1=a1)
    sector("piping", 1.475, 1.49, 0.26, 0.012, "#8a9a22", fillet=0)


def round_table(a):
    tx(cyl(a, "top", 0.43, 0.025, (0, 0, 0.43), "Z", col="#f6f6f3", rough=0.15, fillet=0.008, **PL), "stone_white")
    W = dict(fin="PLASTIC", col="#eeeeeb", rough=0.3)
    for i in range(4):
        ang = math.radians(45 + 90 * i)
        cyl(a, "leg", 0.011, 0.43, (0.3 * math.cos(ang), 0.3 * math.sin(ang), 0), "Z", **W)
    for z, r in ((0.10, 0.3), (0.405, 0.3)):
        part(a, "leg_ring", [C(0.011, (r, 0))], 0, loc=(0, 0, z), plane="XZ", revolve={"axis": "Z", "segments": 64},
             **W)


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
    plate(a, "plate", 0.17, 0.26, 0.006, col=STEEL, rough=0.25, fillet=0.0015, **METAL)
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

