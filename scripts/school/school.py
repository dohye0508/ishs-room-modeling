# 신관 1~2층을 하나로: 로비 + 1층 복도 + 계단 + 2층 복도 + 강당. 치수는 영상에서 잰 값.
# 원점 = 로비 서쪽 벽과 1층 복도 북쪽 벽이 만나는 모서리. +X 강당 쪽, +Y 유리문 쪽, z=0 로비 바닥.
# 실행: blender -b --factory-startup --python school.py -- <EX-CAD> <출력 폴더>
import math
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE / "spaces")]
import bpy  # noqa: E402
import kit as k  # noqa: E402
import sk  # noqa: E402
from sk import *  # noqa: E402,F403
import lobby_parts as lp  # noqa: E402

SKY, WHITE, LIME = "#8ed3ea", "#efeee8", "#a7c944"
FLOOR, DARK, CEIL, STAIR = "#cbc3b6", "#7b7c7b", "#e6e6e2", "#bab5aa"
STEEL, FRAME, NIGHT = "#b9b7ae", "#a9a59c", "#3d5cc0"      # NIGHT: 뷰어가 0.16 배로 어둡게 칠하는 유리의 바탕색
WOOD, WOOD_D, RAIL = "#c4a16e", "#b48d5c", "#8a5238"
H1, H2, F2, BAND = 2.84, 2.47, 4.2, 1.1
YS, X0, XA, XB, XC, YE, YC, YN = -2.63, -16.14, -13.88, -10.95, -8.72, 0.7, 3.4, 5.65   # 복도 남벽, 계단실 기준선
SKYW, AUDW, YL = 11.25, 11.45, 8.15          # 강당 앞벽 양면, 휴게 자리 뒷벽
SW = (BAND, SKY, WHITE)
LW = (BAND, LIME, WHITE)


# ---------------------------------------------------------------- 공용 부품
def floor(a, pts, z=0.0, t=0.05):
    o = part(a, "floor", poly(pts), t, loc=(0, 0, z - t), col=FLOOR, **PL)
    return tx(o, "lobby_floor")


def ceiling(a, pts, z, t=0.04):
    return tx(part(a, "ceiling", poly(pts), t, loc=(0, 0, z), col=CEIL, **PL), "ceiling_tile")


def patch(a, x0, x1, y0, y1, z=0.0):
    return bx(a, "dark", x0, x1, y0, y1, z, z + 0.003, "terrazzo_dark", DARK)


def tactile(a, x0, x1, y0, y1, z=0.0):
    """노란 점자 블록 (0.3 m 판 + 점)"""
    bx(a, "tactile", x0, x1, y0, y1, z, z + 0.005, "tactile", "#dca52c")


def glazing(a, axis, c, us, z0, z1, rails, t=0.07, col=FRAME, glass=NIGHT, sol=True, open_bays=()):
    """금속 틀 유리벽. us = 세로대 중심들, rails = 가로대 중심 높이들. open_bays = {칸: 문 높이} 은 유리를 비운다."""
    b = 0.055
    zs = [z0 - 0.0] + list(rails) + [z1]
    holes, u0, u1 = [], us[0] - b / 2, us[-1] + b / 2
    for i, (p, q) in enumerate(zip(us, us[1:])):
        for j, (r, s) in enumerate(zip(zs, zs[1:])):
            holes.append((p + b / 2, q - b / 2, r + (b if j == 0 else b / 2), s - (b if j == len(zs) - 2 else b / 2)))
    sheet(a, "frame", axis, c - t / 2, t, u0, u1, z0, z1, holes, None, col, **METAL)
    sheet(a, "glass", axis, c - 0.006, 0.012, u0 + .01, u1 - .01, z0 + .01, z1 - .01, (), "glass", glass)
    if sol:
        solid(*((u0, c - .05, z0, u1, c + .05, z1) if axis == "x" else (c - .05, u0, z0, c + .05, u1, z1)))


def glass_door(a, axis, c, u0, u1, z0, h, side=-1, strip="#2b3f9a"):
    """유리벽 앞에 덧댄 양여닫이 유리문(잠김): 문틀, 손잡이, 파란 띠. side = 실내 방향 부호"""
    m, b = (u0 + u1) / 2, 0.05
    bars = [(u0, u0 + b), (m - b, m - .004), (m + .004, m + b), (u1 - b, u1)]
    q = c + side * 0.05
    sk.DOORS.append(dict(id=f"g{round(m * 100)}_{round(z0)}", c=[m, c, z0] if axis == "x" else [c, m, z0], w=u1 - u0, h=h, t=.05, along=axis, leaves=[], locked=True))
    for p0, p1 in bars:
        sheet(a, "leaf", axis, q - .02, .04, p0, p1, z0 + .01, z0 + h, (), None, "#b7b4aa", **METAL)
    for r0, r1 in ((.01, .1), (h - .07, h)):
        sheet(a, "leaf", axis, q - .019, .038, u0, u1, z0 + r0, z0 + r1, (), None, "#b7b4aa", **METAL)
    sheet(a, "strip", axis, q + side * .001 - .001, .002, u0 + b, u1 - b, z0 + .88, z0 + 1.0, (), "plain", strip)
    for e in (-1, 1):
        s0 = m + e * .12
        for w0, w1, zz in ((-.055, .055, .945),):
            sheet(a, "mark", axis, q + side * .003 - .001, .002, m + e * .42 + w0 * 2.4, m + e * .42 + w1 * 2.4, z0 + zz - .012,
                  z0 + zz + .012, (), "plain", "#e9eef5")
        y = q + side * .075
        p = (s0, y, z0 + .72) if axis == "x" else (y, s0, z0 + .72)
        cyl(a, "pull", .016, .62, p, "Z", col="#ddd9cd", **METAL)
        for zz in (.8, 1.26):
            p0 = (s0, min(q, y), z0 + zz) if axis == "x" else (min(q, y), s0, z0 + zz)
            cyl(a, "post", .008, .075, p0, "Y" if axis == "x" else "X", col="#ddd9cd", **METAL)


def exit_sign(a, x, y, zc, along="y"):
    """천장에 매단 비상구 표시등 (양면)"""
    sx, sy = (.03, .27) if along == "y" else (.27, .03)
    bx(a, "exit_cap", x - sx / 2 - .012, x + sx / 2 + .012, y - sy / 2 - .012, y + sy / 2 + .012, zc - .045, zc, None, "#c9cdca")
    o = bx(a, "exit", x - sx / 2, x + sx / 2, y - sy / 2, y + sy / 2, zc - .20, zc - .045, None, "#ffffff")
    o.data.materials[0] = sk.mat("img", "exit")


def detector(a, x, y, zc):
    cyl(a, "det", .055, .035, (x, y, zc - .035), "Z", col="#efefec", fillet=.01, **PL)


def ring(a, x, y, zc, r=.13):
    part(a, "spk", [C(r), C(r - .012)], .006, loc=(x, y, zc - .006), col="#a9a79f", **PL)
    cyl(a, "spk_in", r - .012, .003, (x, y, zc - .003), "Z", col="#dedcd4", **PL)


def ac(a, x, y, zc):
    k.ac_cassette(place(asm("AC", a), (x, y, zc)))


def rail(a, pts, brk=1.0):
    """벽 손잡이: 꺾은선을 따라 둥근 나무색 봉"""
    for p, q in zip(pts, pts[1:]):
        tube(a, "rail", p, q, .021, col=RAIL, **PL)
        L = math.dist(p, q)
        for i in range(int(L / brk + .5)):                   # 벽 받침
            f = (i + .5) / max(1, int(L / brk + .5))
            m = [p[j] + (q[j] - p[j]) * f for j in range(3)]
            bx(a, "rail_foot", m[0] - .02, m[0] + .02, m[1] - .02, m[1] + .02, m[2] - .06, m[2] - .015, "plain", "#6b4636")
    for p in pts:
        part(a, "rail_ball", [C(.0212)], .03, loc=(p[0], p[1], p[2] - .015), col=RAIL, **PL)


def flight(a, axis, c0, c1, u0, z0, n, going, tread, under=.22, rise=.15, nose=True):
    """n 단 계단 덩어리(단면 다각형을 폭만큼 밀어 냄) + 충돌 상자 + 파란 미끄럼막이"""
    pts = []
    for i in range(n):
        u = u0 + going * tread * i
        pts += [(u, z0 + rise * i), (u, z0 + rise * (i + 1))]
    ue = u0 + going * tread * (n - 1)
    pts += [(ue + going * .02, z0 + rise * n), (ue + going * .02, z0 + rise * n - under - .02),
            (u0 + going * .12, z0 - under + .06), (u0, z0 - .0)]
    pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
    if pts[0] == pts[-1]:
        pts.pop()
    o = slab_poly(a, "flight", axis, c0, c1 - c0, pts, None, STAIR)
    tx(o, "stair")
    for i in range(n - 1):
        a0, a1 = u0 + going * tread * i, u0 + going * tread * (i + 1)
        z = z0 + rise * (i + 1)
        solid(*((a0, c0, z - rise - .05, a1, c1, z) if axis == "x" else (c0, a0, z - rise - .05, c1, a1, z)))
    if nose:
        for i in (0, n - 1):
            q0, q1, z = u0 + going * tread * i + going * .03, u0 + going * tread * i + going * .055, z0 + rise * (i + 1)
            r = (min(q0, q1), max(q0, q1))
            bx(a, "nosing", *((r[0], r[1], c0 + .08, c1 - .08) if axis == "x" else (c0 + .08, c1 - .08, r[0], r[1])),
               z - .001, z + .003, "plain", "#27305e")


def sloped(a, axis, c, side, us, base, ops=()):
    """계단 옆벽 마감: 코 선(us, base)을 따라 기운 하늘색 띠와, 그 아래 검은 걸레받이(계단과의 틈을 메움)"""
    for name, lo, hi, t, col, kind in (("band", .06, BAND, SKIN * 1.6, SKY, "paint"), ("skirt", -.17, .10, SKIRT, BLACK, "plain")):
        pts = [(u, z + hi) for u, z in zip(us, base)] + [(u, z + lo) for u, z in zip(us, base)][::-1]
        cc = c if side > 0 else c - t
        pl, loc = ("XZ", (0, cc, 0)) if axis == "x" else ("YZ", (cc, 0, 0))
        cuts = [{"plane": pl, "shapes": [R(o[1] - o[0], o[3] - o[2], ((o[0] + o[1]) / 2, (o[2] + o[3]) / 2))], "offset": -.02,
                 "depth": t + .04} for o in ops]
        tx(part(a, name, poly(pts), t, loc=loc, plane=pl, col=col, cuts=cuts, **PL), kind)


def alu_window(a, axis, c, face, u0, u1, z0, z1, cols=2, split=None, sill=True, deep=.12):
    """외벽의 흰 알루미늄 창. face = 실내 벽면 좌표에서 실내 방향 부호. c = 유리면 좌표. split = 아래 여닫이 칸 높이"""
    b, t = .05, .05
    zs = [z0, z1] if split is None else [z0, z0 + split, z1]
    holes = []
    for r, s in zip(zs, zs[1:]):
        n = cols if (split is not None and r == z0) or split is None else 1
        w = (u1 - u0) / n
        for i in range(n):
            holes.append((u0 + w * i + (b if i == 0 else b / 2), u0 + w * (i + 1) - (b if i == n - 1 else b / 2),
                          r + (b if r == z0 else b / 2), s - (b if s == z1 else b / 2)))
    sheet(a, "alu", axis, c - t / 2, t, u0, u1, z0, z1, holes, None, "#c5c9cd", **PL)
    sheet(a, "glass", axis, c - .004, .008, u0 + .01, u1 - .01, z0 + .01, z1 - .01, (), "glass", "#4a3f3c")
    if split is not None:                                     # 아래 칸 손잡이
        for h in holes[:cols]:
            m = (h[0] + h[1]) / 2
            q = c + face * .035
            sheet(a, "latch", axis, q - .01, .02, m - .05, m + .05, z0 + .10, z0 + .125, (), "plain", "#f0f0ee")
    if sill:
        w = c + face * deep
        lo, hi = min(c, w + face * .02), max(c, w + face * .02)
        bx(a, "sill", *((u0 - .02, u1 + .02, lo, hi) if axis == "x" else (lo, hi, u0 - .02, u1 + .02)), z0 - .03, z0,
           "plain", "#2c2b2c")


def sign(a, x, face, z, d, col="#8a2330"):
    """벽에서 튀어나온 실명패(글자 없음). d = 튀어나오는 방향(+1/-1, y)"""
    y0, y1 = sorted((face, face + d * .30))
    bx(a, "sign", x - .012, x + .012, y0, y1, z, z + .19, "plain", "#f0efea")
    e0, e1 = sorted((face, face + d * .035))
    bx(a, "sign_edge", x - .015, x + .015, e0, e1, z - .003, z + .193, "plain", "#3a3032")
    bx(a, "sign_red", x - .015, x + .015, y0, y1, z - .006, z + .012, "plain", col)
    bx(a, "sign_line", x - .0135, x + .0135, min(face + d * .08, face + d * .26), max(face + d * .08, face + d * .26),
       z + .075, z + .115, "plain", "#6d6a69")


def hydrant(a, axis, c, d, u0, u1, z0, z1):
    """소화전함: 스테인리스 문, 빨간 표시등·발신기, 안내문"""
    q = lambda t0, t1: min(c + d * t0, c + d * t1)  # noqa: E731
    m = u0 + (u1 - u0) * .62
    sheet(a, "box", axis, q(0, .03), .03, u0, u1, z0, z1, (), "metal", "#a8a59d")
    sheet(a, "door", axis, q(.03, .038), .008, u0 + .03, u1 - .03, z0 + .04, z1 - .3, (), "metal", "#b9b6ad")
    sheet(a, "panel", axis, q(.03, .036), .006, u0 + .03, u1 - .03, z1 - .26, z1 - .03, (), "metal", "#8f8d87")
    ax = "Y" if axis == "x" else "X"
    P = lambda u, z, t: (u, q(t, t + .02), z) if axis == "x" else (q(t, t + .02), u, z)  # noqa: E731
    cyl(a, "alarm", .062, .02, P(m, z1 - .145, .034), ax, col="#b4232c", **PL)
    cyl(a, "lamp", .034, .02, P(m - (u1 - u0) * .24, z1 - .145, .045), ax, col="#ff3b3b", emit=1.6, **PL)
    for i, (w0, w1, zz) in enumerate(((.08, .34, .42), (.52, .84, .5))):
        w = u1 - u0
        sheet(a, "note", axis, q(.038, .04), .002, u0 + w * w0, u0 + w * w1, z1 - zz - .16, z1 - zz + .08, (), "paper",
              "#e9e8e4")


def padded_leaf(e, w, h):
    """강당 문짝: 짙은 갈색 문 + 금색 테 + 남색 누빔 판(은색 단추). 앞뒤 같은 모양."""
    BR, NV, GD = "#3a2b28", "#1a1f3c", "#c9a04e"
    k.tx(box(e, "leaf", (w, .042, h - .012), (w / 2 + .002, 0, .008), col=BR, **PL), "leather")
    px, pw, z0, z1 = w / 2, w - .30, .13, h - .17
    zc, ph = (z0 + z1) / 2, z1 - z0
    for d in (-1, 1):
        y = d * .021
        loc = lambda t: y if d > 0 else y - t  # noqa: E731
        part(e, "gold", [R(pw + .06, ph + .06, (px, zc)), R(pw + .024, ph + .024, (px, zc))], .012, plane="XZ",
             loc=(0, loc(.012), 0), col=GD, metal=1.0, **PL)
        part(e, "gold", [R(pw + .012, ph + .012, (px, zc)), R(pw, ph, (px, zc))], .010, plane="XZ", loc=(0, loc(.010), 0),
             col="#e2c98c", metal=1.0, **PL)
        k.tx(part(e, "pad", [R(pw, ph, (px, zc))], .008, plane="XZ", loc=(0, loc(.008), 0), col=NV, fin="FABRIC"),
             "fabric")
        part(e, "button", [C(.015, (px + sx * pw * .24, z0 + ph * (i + .5) / 6)) for sx in (-1, 1) for i in range(6)],
             .014, plane="XZ", loc=(0, loc(.014), 0), col="#d9dadd", metal=1.0, **PL)
        hx = w - .075
        part(e, "pull", [R(.028, .16, (hx, 1.06))], .03, plane="XZ", loc=(0, loc(.03), 0), col="#d6d2c6", **METAL)
        part(e, "key", [R(.03, .12, (hx, .88))], .012, plane="XZ", loc=(0, loc(.012), 0), col="#5b4a45", **METAL)


def wood_leaf(e, w, h):
    """교실 나무 문짝: 가로 판 나눔 + 살창 + 손잡이"""
    k.tx(box(e, "leaf", (w, .038, h - .01), (w / 2 + .002, 0, .006), col=WOOD, fin="WOOD"), "wood")
    for d in (-1, 1):
        y = d * .019
        loc = lambda t: y if d > 0 else y - t  # noqa: E731
        part(e, "groove", [R(w - .16, .008, (w / 2, z)) for z in (.12, .52, .92, 1.36, 1.9)], .002, plane="XZ",
             loc=(0, loc(.002), 0), col="#7d5834", **PL)
        part(e, "slot_rim", [R(.44, .13, (w / 2, 1.12)), R(.40, .09, (w / 2, 1.12))], .006, plane="XZ",
             loc=(0, loc(.006), 0), col=WOOD_D, fin="WOOD")
        k.tx(part(e, "slot", [R(.40, .09, (w / 2, 1.12))], .003, plane="XZ", loc=(0, loc(.003), 0), col="#20262b", **PL),
             "glass")
        part(e, "knob", [C(.028, (w - .07, 1.0))], .05, plane="XZ", loc=(0, loc(.05), 0), col="#cfccc2", **METAL)


def wood_door(a, x, face, d, z0, hall, room=None, sign_side=0, w=1.0):
    """복도 나무 문: 벽 두께만큼 깊은 틀 + 위 채광창 + 문짝. face = 복도 쪽 벽면 y, d = 복도 방향 부호(+1: 복도가 +y).
    room 이 있으면 여닫을 수 있는 문, 없으면 닫힌 문."""
    e = place(asm("WoodDoor", a), (x, face, z0), 0 if d < 0 else 180)
    top = hall - .04
    k.tx(k.plate(e, "frame", 0, 0, .19, y=.17, col=WOOD_D, fin="WOOD",
                 shapes=[R(w + .13, top + .02, (0, top / 2 - .01)), R(w, 2.03, (0, 1.015)), R(w, top - 2.13, (0, (top + 2.05) / 2))]),
         "wood")
    k.tx(k.plate(e, "transom", w, top - 2.13, .01, y=.08, z=(top + 2.05) / 2, col="#2a3438", **PL), "glass")
    if room:
        door("wood", "x", face - d * .06, (x - w / 2, x + w / 2), z0, 2.02, 1, hinge=0 if d < 0 else 1,
             build=wood_leaf, name=room)
    else:
        wood_leaf(place(asm("WoodLeaf", e), (-w / 2, .06, 0)), w, 2.02)
        solid(x - w / 2, face - d * .02, z0, x + w / 2, face - d * .12, z0 + 2.1)
        sk.DOORS.append(dict(id=f"x{len(sk.DOORS)}_{round(x * 100)}_{round(z0)}", c=[x, face, z0], w=w, h=2.02, t=.05, along="x", leaves=[], locked=True))
    if sign_side:
        sign(a, x + sign_side * .78, face, z0 + 2.0, d)


def door_ops(x, z0, hall, w=1.0):
    return (x - w / 2 - .03, x + w / 2 + .03, z0 - .02, z0 + hall - .06)


def wood_window(a, x, face, d, z0, z1, w=1.55, base=0.0, glass="#24343a", clear=False):
    """복도 나무 격자 창: 깊은 틀 + 안쪽 2x2 미닫이"""
    e = place(asm("WoodWin", a), (x, face, base), 0 if d < 0 else 180)
    zc, h = (z0 + z1) / 2, z1 - z0
    k.tx(k.plate(e, "frame", 0, 0, .19, y=.17, col=WOOD_D, fin="WOOD",
                 shapes=[R(w, h, (0, zc)), R(w - .11, h - .11, (0, zc))]), "wood")
    iw, ih = w - .11, h - .11
    cw, ch = (iw - .055 * 3) / 2, (ih - .055 * 2 - .075) / 2
    holes = [R(cw, ch, (sx * (cw + .055) / 2, zc + sz * (ch + .075) / 2)) for sx in (-1, 1) for sz in (-1, 1)]
    k.tx(k.plate(e, "sash", 0, 0, .04, y=.09, col=WOOD, fin="WOOD", shapes=[R(iw, ih, (0, zc))] + holes), "wood")
    k.tx(k.plate(e, "pane", iw - .02, ih - .02, .008, y=.075, z=zc, col=glass, alpha=.35 if clear else None, **PL), "glass")
    solid(x - w / 2, face - d * .02, base + z0, x + w / 2, face - d * .12, base + z1)


def bench(a, x, face, d, w=1.5, z=0.0, col="#c39a74"):
    """복도 벽 앞 긴 책상"""
    e = place(asm("Bench", a), (x, face, z), 0 if d < 0 else 180)
    k.tx(box(e, "top", (w, .45, .028), (0, -.27, .70), col=col, fin="WOOD"), "wood")
    for sx in (-1, 1):
        box(e, "post", (.05, .05, .68), (sx * (w / 2 - .12), -.27, .03), col="#d6d6d2", **PL)
        box(e, "foot", (.05, .42, .035), (sx * (w / 2 - .12), -.27, 0), col="#4b4d50", **PL)
    box(e, "beam", (w - .24, .03, .08), (0, -.2, .55), col="#d6d6d2", **PL)
    solid(x - w / 2, face + d * .04, z, x + w / 2, face + d * .50, z + .73)


def stanchion(a, p, q, z=0.0):
    """빨간 벨트 차단봉 두 개"""
    for x, y in (p, q):
        cyl(a, "st_base", .16, .025, (x, y, z), "Z", col="#1d1e20", fillet=.008, **PL)
        cyl(a, "st_post", .028, .92, (x, y, z + .02), "Z", col="#1d1e20", **PL)
        cyl(a, "st_cap", .04, .03, (x, y, z + .92), "Z", col="#2a2b2e", **PL)
    if abs(p[0] - q[0]) > abs(p[1] - q[1]):
        bx(a, "belt", p[0], q[0], p[1] - .004, p[1] + .004, z + .84, z + .89, "fabric", "#c3222c")
    else:
        bx(a, "belt", p[0] - .004, p[0] + .004, p[1], q[1], z + .84, z + .89, "fabric", "#c3222c")
    solid(min(p[0], q[0]) - .05, min(p[1], q[1]) - .05, z, max(p[0], q[0]) + .05, max(p[1], q[1]) + .05, z + .95)


def elevator(a, z0):
    """승강기 문: 스테인리스 틀·문 두 짝·표시기·호출 단추. y=YE 벽, 앞은 -Y"""
    x0, x1, y = -12.9, -11.85, YE
    m = (x0 + x1) / 2
    sheet(a, "ev_frame", "x", y - .02, .1, x0, x1, z0, z0 + 2.4, [(x0 + .05, x1 - .05, z0 - .02, z0 + 2.03)], "metal",
          "#b3aea2")
    for p, q in ((x0 + .05, m - .003), (m + .003, x1 - .05)):
        sheet(a, "ev_leaf", "x", y + .035, .03, p, q, z0 + .005, z0 + 2.03, (), "metal", "#a69f91")
    sheet(a, "ev_ind", "x", y - .028, .01, m - .34, m + .34, z0 + 2.13, z0 + 2.27, (), "plain", "#1a1b1d")
    sheet(a, "ev_num", "x", y - .031, .004, m - .02, m + .02, z0 + 2.17, z0 + 2.23, (), None, "#ff4038", emit=1.2, fin="PLASTIC")
    sheet(a, "ev_note", "x", y + .031, .004, m - .13, m - .02, z0 + 1.25, z0 + 1.45, (), "paper", "#d9d26a")
    sheet(a, "ev_note", "x", y + .031, .004, m + .02, m + .13, z0 + 1.25, z0 + 1.45, (), "paper", "#e2e4e6")
    sheet(a, "ev_call", "x", y - .02, .02, -11.56, -11.45, z0 + .78, z0 + 1.02, (), "metal", "#aaa594")
    sheet(a, "ev_btn", "x", y - .024, .005, -11.525, -11.485, z0 + .92, z0 + .98, (), "plain", "#28324d")
    solid(x0, y - .02, z0, x1, y + .1, z0 + 2.4)


# ---------------------------------------------------------------- 1층 로비
def lobby():
    ZONE[0] = "lobby"
    s, c, p = root("Lobby"), root("LobbyCeil"), root("LobbyProps")
    pts = [(-.15, -11.15), (AUDW, -11.15), (AUDW, YL + .15), (7.34, YL + .15), (7.34, 3.2), (-.15, 3.2)]
    floor(s, pts)
    ceiling(c, pts, H1)
    solid(-.2, -11.2, -.3, AUDW, YL + .2, 0); solid(-.2, -11.2, H1, AUDW, YL + .2, H1 + .2)
    for x in (1.95, 5.4, 8.82):
        for y in (-8.4, -5.0, -1.5, 1.93, 5.37):
            if (y > 3 and x < 7.3) or (y < -5.4 and x < 7.3):
                continue
            patch(s, x - .365, x + .365, y - .365, y + .365)
    # 서쪽 벽: 복도 입구 양옆
    wall(s, "y", (-.15, 0), (0, 3.3), (0, H1), pos=SKY)
    wall(s, "y", (-.15, 0), (-5.8, YS), (0, H1), pos=SKY)
    # 회색 문(창고)과 위 스피커, 콘센트
    sheet(p, "grey_door", "y", 0, .03, -4.14, -3.34, .02, 1.96, (), "paint", "#d8d3ca")
    sheet(p, "grey_door_in", "y", .03, .004, -4.09, -3.39, .07, 1.91, (), "paint", "#dedad1")
    cyl(p, "grey_knob", .022, .05, (.03, -4.04, .98), "X", col="#cfcac0", **METAL)
    sheet(p, "grey_note", "y", .034, .002, -3.84, -3.64, 1.62, 1.72, (), "paper", "#ecebe6")
    cyl(p, "speaker", .08, .05, (0, -3.72, 2.66), "X", col="#e8e6e0", **PL)
    # 층별 안내판 (검은 판 + 주황 제목 + 층 막대)
    sheet(p, "info", "y", 0, .02, .30, .92, .88, 1.80, (), "plain", "#17161a")
    o = sheet(p, "info_img", "y", .02, .002, .315, .905, .895, 1.785, (), "plain", "#222222")
    o.data.materials[0] = sk.mat("img", "info")
    sheet(p, "switch", "y", 0, .008, 1.02, 1.62, 1.03, 1.15, (), "plain", "#e9e9e4")
    for i in range(6):
        sheet(p, "switch_b", "y", .008, .004, 1.05 + i * .095, 1.12 + i * .095, 1.06, 1.12, (), "plain", "#56607a")
    sheet(p, "switch2", "y", 0, .008, .12, .24, 1.03, 1.15, (), "plain", "#e9e9e4")
    # 정면 유리벽 + 양여닫이 유리문 2조
    us = [.05, 1.25, 3.0, 4.05, 5.8, 7.31]
    glazing(p, "x", 3.14, us, 0, H1, (1.0, 2.05))
    for u0, u1 in ((1.29, 2.96), (4.09, 5.76)):
        glass_door(p, "x", 3.14, u0, u1, 0, 2.0)
        tactile(s, (u0 + u1) / 2 - .75, (u0 + u1) / 2 + .75, 2.42, 2.72)
        exit_sign(c, (u0 + u1) / 2, 2.95, H1, along="x")
    solid(-.2, 3.05, 0, 7.4, 3.4, H1)
    bx(p, "corner", 7.27, 7.42, 3.07, 3.22, 0, H1, None, "#cfc8b4", fin="BRUSHED_METAL")
    glazing(p, "y", 7.36, [3.2, 4.85, 6.5, YL - .02], 0, H1, (2.05,))
    # 휴게 자리 (북동쪽)
    slits = [(x - .27, x + .27, 1.22, 2.7) for x in (9.09, 10.70)]
    wall(s, "x", (YL, YL + .2), (7.3, AUDW), (0, H1), slits, neg=SKY)
    for u0, u1, z0, z1 in slits:
        alu_window(p, "x", YL + .13, -1, u0, u1, z0, z1, 1, split=.5)
    for rz, half in ((5, 40), (-85, 40), (115, 28)):
        q = root("Sofa", loc=(9.37, 6.08, 0), rz=rz); lp.sofa(q, half)
    lp.round_table(root("RoundTable", loc=(9.37, 6.08, 0)))
    solid(8.94, 5.65, 0, 9.80, 6.51, .46)
    for ang in [95 + v for v in (-34, -17, 0, 17, 34)] + [5 + v for v in (-34, -17, 0, 17, 34)] + [205 + v for v in (-22, 0, 22)]:
        sx, sy = 9.37 + 1.16 * math.cos(math.radians(ang)), 6.08 + 1.16 * math.sin(math.radians(ang))
        solid(sx - .24, sy - .24, 0, sx + .24, sy + .24, .8)
    # 기둥
    q = root("Column")
    bx(q, "shaft", 7.28, 7.98, 0, .69, 0, H1, "paint", SKY, sol=True)
    bx(q, "base", 7.268, 7.992, -.012, .702, 0, .09, "plain", BLACK)
    bx(q, "cap", 7.27, 7.99, -.01, .70, H1 - .022, H1, "plain", "#35373a")
    for x in (7.28, 7.98):
        for y in (0, .69):
            bx(q, "guard", x - .02, x + .02, y - .02, y + .02, .09, 1.55, "plain", "#d9c9b4")
    # 하늘색 벽: 강당 문 4조 (강당 쪽 마감은 강당에서)
    DY = (4.115, 1.715, -4.285, -6.685)
    ops = [(y - .92, y + .92, -.02, 2.22) for y in DY]
    wall(s, "y", (SKYW, AUDW - .004), (-11.3, 8.9), (0, 3.25), ops, neg=None, col=False)
    sheet(s, "skin", "y", SKYW - SKIN, SKIN, -11.1, YL + .1, 0, H1, ops, "paint", SKY)
    sheet(s, "skirt", "y", SKYW - SKIRT, SKIRT, -11.1, YL + .1, 0, .09, ops, "plain", BLACK)
    sheet(s, "toptrim", "y", SKYW - SKIRT, SKIRT, -11.1, YL + .1, H1 - .022, H1, (), "plain", "#35373a")
    ys = sorted([-11.3, 8.9] + [v for o in ops for v in o[:2]])
    for i in range(0, len(ys), 2):
        solid(SKYW, ys[i], 0, AUDW, ys[i + 1], 3.2)
    solid(SKYW, -11.3, 2.2, AUDW, 8.9, 3.2)
    for i, y in enumerate(DY):
        e = root(f"PadFrame{i}")                              # 밝은 문틀
        sheet(e, "casing", "y", SKYW - .03, AUDW - SKYW + .06, y - .98, y + .98, 0, 2.28, [(y - .90, y + .90, -.05, 2.2)],
              "paint", "#d6cfc6")
        door("padded", "y", SKYW + .06, (y - .895, y + .895), 0, 2.19, 2, build=padded_leaf, name=f"aud{i}")
    # 명판(글자 없음), 텔레비전, 콘센트판, 안내문
    q = root("Plaque", loc=(SKYW - .004, -1.45, 2.42), rz=-90); lp.plaque(q)
    q = root("TV", loc=(SKYW - .42, -1.6, 0), rz=-90); lp.tv_stand(q)
    solid(10.45, -2.55, 0, 11.2, -.65, 1.95)
    q = root("WallPlate", loc=(SKYW - .004, -.12, .62), rz=-90); lp.wall_plate(q)
    sheet(p, "note", "y", SKYW - .012, .006, -2.96, -2.72, 1.48, 1.64, (), "paper", "#eceae4")
    # 천장 등
    for x in (1.36, 5.36, 9.45):
        for y in (.92, -1.38, -3.69, -6.05):
            if x < 5 and y < -5:
                continue
            led(c, x, y, H1, 40)
    led(c, 9.4, 3.26, H1, 40); led(c, 9.4, 6.0, H1, 40); led(c, 9.45, -8.45, H1, 40)
    for x, y in ((2.8, -1.5), (7.7, -1.85), (7.5, -6.5)):
        ac(c, x, y, H1)
    for x, y in ((3.9, .1), (7.6, -3.4), (2.2, -3.7), (9.4, 2.1)):
        ring(c, x, y, H1)
    for x, y in ((6.6, 2.3), (4.0, -2.6), (10.4, -2.7), (1.0, 1.9), (8.6, -7.1)):
        detector(c, x, y, H1)
    exit_sign(c, .55, -1.32, H1)
    probes(.3, 11, -5.4, 3, 0); probes(7.5, 11, 3.2, 7.9, 0); probes(7.5, 11, -10.8, -5.5, 0)
    office(s, c, p)


def office(s, c, p):
    """행정실 유리 칸막이와 안내대, 안쪽, 남동쪽 대기 자리"""
    Y, WB = -5.65, "#8d7f76"
    # 나무 띠와 위쪽 벽
    bx(p, "fascia", 0, 7.3, Y - .1, Y, 1.98, 2.42, "wood", WB, sol=True)
    bx(p, "over", 0, 4.57, Y - .09, Y - .01, 2.42, H1, "paint", "#c9c9c5", sol=True)
    bx(p, "over_side", 4.49, 4.57, -11.0, Y - .09, 2.42, H1, "paint", "#c9c9c5")
    # 유리 + 세로 나무 살
    bx(p, "sill", 0, 3.45, Y - .09, Y - .01, 0, .08, "plain", "#cfc7ba")
    bx(p, "frost", .02, 3.4, Y - .055, Y - .045, .08, 1.98, "frost", "#a9c4bd")
    solid(0, Y - .1, 0, 3.45, Y, 2)
    for i in range(8):
        x = .03 + i * .48
        bx(p, "post", x - .025, x + .025, Y - .1, Y + .01, .08, 1.98, "paint", "#d8cdbd")
    for i in range(22):
        z = .95 + i * .046
        bx(p, "blind", .05, 3.35, Y - .046, Y - .0435, z, z + .017, "plain", "#c3d6d1")
    sheet(p, "note", "x", Y - .044, .004, 2.45, 2.85, 1.02, 1.24, (), "paper", "#eeede9")
    # 유리문(여닫힘)
    bx(p, "jamb", 3.42, 3.5, Y - .1, Y, 0, 1.98, "metal", "#b7b4aa", sol=True)
    bx(p, "jamb", 4.4, 4.62, Y - .1, Y, 0, 1.98, "paint", "#d9d6cd", sol=True)

    def frosted(e, w, h):
        box(e, "pane", (w - .02, .012, h - .16), (w / 2, 0, .08), col="#9dbcb2", alpha=.55, **PL)
        for z, hh in ((.005, .08), (h - .08, .08)):
            box(e, "rail", (w, .035, hh), (w / 2, 0, z), col="#b7b4aa", **METAL)
        for d in (-1, 1):
            cyl(e, "pull", .013, .5, (w - .09, d * .05, .8), "Z", col="#d9d5c9", **METAL)
            for z in (.86, 1.24):
                cyl(e, "pin", .007, .05, (w - .09, min(0, d * .05), z), "Y", col="#d9d5c9", **METAL)
    door("glass", "x", Y - .05, (3.5, 4.4), 0, 1.97, 1, hinge=1, build=frosted, name="office")
    # 안내대: 검은 상판, 흰 대리석 기둥
    bx(p, "counter", 4.62, 6.9, Y - .7, Y + .02, 0, .74, "paint", "#3a3a3e")
    bx(p, "counter_top", 4.62, 6.9, Y - .75, Y + .06, .74, .78, "granite", "#26262a")
    bx(p, "counter_hi", 4.62, 5.75, Y - .72, Y - .38, .78, 1.08, "granite", "#232327")
    solid(4.62, Y - .75, 0, 6.9, Y + .06, 1.08)
    bx(p, "marble", 6.9, 7.3, Y - .4, Y, 0, 1.98, "stone", "#dfe0de", sol=True)
    k.tx(box(p, "chair_g", (.42, .06, .4), (6.4, Y - 1.05, .62), col="#8fb52e", **PL), "fabric")
    # 앞의 바퀴 달린 책상 2개
    for x in (5.35, 6.75):
        q = root("RollDesk", loc=(x, -5.17, 0))
        k.tx(box(q, "top", (1.36, .5, .03), (0, 0, .70), col="#c79b72", fin="WOOD"), "wood")
        for sx in (-1, 1):
            box(q, "leg", (.05, .05, .62), (sx * .58, 0, .08), col="#3b3d42", **PL)
            box(q, "foot", (.05, .5, .04), (sx * .58, 0, .05), col="#3b3d42", **PL)
            for sy in (-1, 1):
                cyl(q, "wheel", .03, .025, (sx * .58 - .012, sy * .21, .03), "X", col="#1d1e20", **PL)
        box(q, "beam", (1.12, .03, .1), (0, 0, .52), col="#3b3d42", **PL)
        solid(x - .68, -5.42, 0, x + .68, -4.92, .73)
    # 바깥 벽들
    wall(s, "x", (-11.15, -11.0), (-.15, AUDW), (0, H1),
         [(1.2, 3.0, .95, 2.35), (4.2, 6.6, .95, 2.35), (9.14, 9.68, 1.22, 2.7), (10.34, 10.88, 1.22, 2.7)],
         pos=WHITE, skirt=(False, True))
    alu_window(p, "x", -11.1, 1, 1.2, 3.0, .95, 2.35, 2, split=.45)
    alu_window(p, "x", -11.1, 1, 4.2, 6.6, .95, 2.35, 3, split=.45)
    for x in (9.41, 10.61):
        alu_window(p, "x", -11.1, 1, x - .27, x + .27, 1.22, 2.7, 1, split=.5)
    sheet(s, "skin", "x", -11.0 + SKIN, SKIN, 7.45, SKYW, 0, H1, [(9.14, 9.68, 1.22, 2.7), (10.34, 10.88, 1.22, 2.7)],
          "paint", SKY)
    wall(s, "y", (-.15, 0), (-11.1, -5.8), (0, H1), pos=WHITE)
    # 행정실 동쪽 벽: 흰 대리석 + 반투명 유리문
    wall(s, "y", (7.3, 7.45), (-11.1, Y - .4), (0, H1), [(-9.0, -8.1, 0, 2.0)], neg=WHITE, pos="#d9dbda", skirt=(True, False))
    for y0, y1 in ((-8.1, Y - .4), (-11.0, -9.0)):
        bx(p, "marble", 7.446, 7.462, y0, y1, 0, 1.98, "stone", "#dfe0de")
    bx(p, "fascia", 7.445, 7.475, -11.0, Y - .02, 1.98, 2.42, "wood", WB)
    bx(p, "frost", 7.36, 7.375, -8.98, -8.12, .04, 1.98, "frost", "#9dbcb2", sol=True)
    cyl(p, "pull", .013, .5, (7.49, -8.22, .8), "Z", col="#d9d5c9", **METAL)
    # 안쪽 가구: 흑백 안락의자, 낮은 탁자, 파란 칸막이, 책상
    for x, y, rz in ((2.6, -8.2, 90), (2.6, -9.2, 90), (4.7, -8.2, -90), (4.7, -9.2, -90)):
        q = root("Arm", loc=(x, y, 0), rz=rz)
        box(q, "base", (.78, .72, .30), (0, 0, .08), col="#1c1c1f", fillet=.03, **PL)
        box(q, "seat", (.5, .55, .12), (0, -.06, .36), col="#e9e8e4", fillet=.03, **PL)
        box(q, "back", (.78, .18, .78), (0, .3, .08), col="#1c1c1f", fillet=.03, **PL)
        box(q, "cush", (.5, .1, .38), (0, .18, .46), col="#e9e8e4", fillet=.03, **PL)
        for sx in (-1, 1):
            box(q, "arm", (.13, .72, .5), (sx * .33, 0, .08), col="#1c1c1f", fillet=.03, **PL)
        solid(x - .4, y - .4, 0, x + .4, y + .4, .85)
    bx(p, "low_table", 3.2, 4.1, -9.4, -8.0, .38, .42, "granite", "#2a2a2e"); bx(p, "low_leg", 3.3, 4.0, -9.3, -8.1, 0, .38, "plain", "#26262a")
    solid(3.2, -9.4, 0, 4.1, -8.0, .42)
    bx(p, "part_w", 2.3, 5.4, -10.12, -10.05, 0, 1.15, "fabric", "#d9dee4", sol=True)
    bx(p, "part_b", 2.3, 5.4, -10.12, -10.05, 1.15, 1.62, "fabric", "#2c61b8")
    bx(p, "cabinet", .05, .5, -10.8, -8.4, 0, 1.75, "paint", "#b9bcbd", sol=True)
    bx(p, "o_desk", .8, 2.2, -7.3, -6.6, .7, .73, "wood", "#c9b698"); bx(p, "o_desk_b", .85, 2.15, -7.25, -7.2, 0, .7, "paint", "#c3c5c6")
    solid(.8, -7.3, 0, 2.2, -6.6, .73)
    bx(p, "o_mon", 1.2, 1.75, -7.05, -7.02, .85, 1.18, "plain", "#17181b"); bx(p, "o_monft", 1.42, 1.53, -7.08, -6.98, .73, .86, "plain", "#17181b")
    for x in (4.65, 5.4, 6.2):
        cyl(c, "spot", .035, .11, (x + .2, -6.35, H1 - .2), "Z", col="#1b1c1e", **PL)
        cyl(c, "spot_l", .028, .003, (x + .2, -6.35, H1 - .203), "Z", col="#fff1d0", emit=2.0, **PL)
    bx(c, "track", 4.7, 6.8, -6.37, -6.33, H1 - .03, H1, "plain", "#1b1c1e")
    led(c, 3.6, -8.7, H1, 30); led(c, 5.7, -7.2, H1, 26)
    probes(.3, 7, -10.8, -6.6, 0)
    # 남동쪽 대기 자리: 세로 살 칸막이 + 붙박이 검은 소파
    for x0, x1 in ((7.46, 8.5), (10.1, SKYW)):
        bx(p, "pt_low", x0, x1, -7.89, -7.81, 0, 1.0, "paint", "#d9cdbb")
        n = max(3, int((x1 - x0) / .125))
        for i in range(n):
            x = x0 + (i + .5) * (x1 - x0) / n
            bx(p, "pt_slat", x - .03, x + .03, -7.875, -7.825, 1.0, 2.0, "paint", "#ddd2c1")
        bx(p, "pt_beam", x0, x1, -7.91, -7.79, 2.0, 2.35, "wood", WB)
        solid(x0, -7.92, 0, x1, -7.78, 2.35)
    for x in (8.5, 10.1):
        cyl(p, "pt_pole", .035, H1, (x, -7.85, 0), "Z", col="#d9d2c4", **PL)
    for x0, x1, y0, y1 in ((7.48, 8.05, -10.95, -8.6), (10.65, 11.22, -10.95, -8.6), (8.05, 10.65, -10.95, -10.4)):
        bx(p, "bs_plinth", x0, x1, y0, y1, 0, .16, "paint", "#d3c6b2")
        bx(p, "bs_seat", x0, x1, y0, y1, .16, .43, "leather", "#1d1d20")
        solid(x0, y0, 0, x1, y1, .8)
    bx(p, "bs_back", 7.48, 7.62, -10.95, -8.6, .43, .82, "leather", "#1a1a1d")
    bx(p, "bs_back", 11.08, 11.22, -10.95, -8.6, .43, .82, "leather", "#1a1a1d")
    bx(p, "bs_back", 7.48, 11.22, -10.98, -10.82, .43, .82, "leather", "#1a1a1d")


# ---------------------------------------------------------------- 1층 복도
def corridor1():
    ZONE[0] = "hall"
    s, c, p = root("Corr1"), root("Corr1Ceil"), root("Corr1Props")
    floor(s, [(X0 - .1, YS - .15), (-.15, YS - .15), (-.15, .1), (XC, .1), (XC, YE), (XB, YE), (XB, YE + .1), (XA, YE + .1), (XA, YE),
              (X0 - .1, YE)])
    ceiling(c, [(X0 - .1, YS - .15), (-.15, YS - .15), (-.15, .1), (XC + .1, .1), (XC + .1, YE), (X0 - .1, YE)], H1)
    solid(X0 - .2, YS - .2, -.3, 0, .2, 0); solid(X0 - .2, 0, -.3, XB, YE, 0); solid(XB, 0, -.3, XC, YE, 0)
    for x in (-.94, -5.96, -11.01, -14.08):
        patch(s, x - .18, x + .18, YS, 0 if x > XC else YE)
    N = {"doors": (-1.05, -7.62), "wins": (-3.22, -5.6)}
    ops = [door_ops(x, 0, 2.62) for x in N["doors"]] + [(x - .74, x + .74, 1.12, 2.5) for x in N["wins"]]
    wall(s, "x", (0, .15), (XC, -.15), (0, H1), ops, neg=SW)
    wall(s, "x", (0, .15), (-.15, 0), (0, H1), (), neg=SW, col=False)
    for x in N["doors"]:
        wood_door(p, x, 0, -1, 0, 2.62, sign_side=-1 if x < -3 else 0)
    for x in N["wins"]:
        wood_window(p, x, 0, -1, 1.12, 2.5, w=1.48, glass="#5d8f8c")
    sheet(p, "poster", "x", -.012, .012, -6.95, -6.45, 1.2, 1.55, (), "plain", "#3fae4e")
    sheet(p, "poster", "x", -.014, .003, -6.91, -6.49, 1.24, 1.51, (), "paper", "#dfe9ea")
    sheet(p, "poster", "x", -.012, .012, -4.68, -4.2, 1.2, 1.5, (), "plain", "#3fae4e")
    sheet(p, "poster", "x", -.014, .003, -4.64, -4.24, 1.24, 1.46, (), "paper", "#dfe9ea")
    sheet(p, "plate", "x", -.008, .008, -4.55, -4.35, .28, .48, (), "metal", "#aaa79f")
    # 남벽: 장애인 화장실 문 2, 안쪽 통로, 소화전, 바깥 유리문
    S = [(-3.4, -2.5), (-7.2, -6.2)]
    ops = [(a, b, -.02, 2.12) for a, b in S] + [(-5.15, -3.65, -.02, H1 + .1), (-11.1, -9.0, -.02, H1 + .1)]
    wall(s, "x", (YS - .15, YS), (X0, -.15), (0, H1), ops, pos=SW)
    wall(s, "x", (YS - .15, YS), (-.15, 0), (0, H1), (), pos=SW, col=False)
    for a, b in S:
        sheet(p, "wc_frame", "x", YS - .13, .12, a, b, 0, 2.12, [(a + .05, b - .05, -.05, 2.0)], "metal", "#8f8f8a")
        sheet(p, "wc_leaf", "x", YS - .10, .035, a + .05, b - .05, .01, 2.0, (), "glass", "#37514c")
        sheet(p, "wc_mark", "x", YS - .064, .003, a + .3, a + .55, 1.3, 1.62, (), "plain", "#b8323a" if a > -5 else "#2f6fc0")
        sheet(p, "wc_mark2", "x", YS - .061, .002, a + .37, a + .48, 1.36, 1.55, (), "plain", "#eef1f2")
        cyl(p, "wc_pull", .012, .45, (b - .14, YS - .03, .85), "Z", col="#c9c5ba", **METAL)
        solid(a, YS - .12, 0, b, YS - .03, 2.1)
        sign(p, b + .22 if a < -5 else a - .2, YS, 2.02, 1)
        sheet(p, "wc_plate", "x", YS, .01, b + .1, b + .3, 1.22, 1.45, (), "plain", "#5a5560")
        sheet(p, "wc_plate", "x", YS, .01, b + .1, b + .3, .82, .98, (), "plain", "#2c4d9a")
    hydrant(p, "x", YS, 1, -6.02, -5.36, .2, 1.42)
    cyl(p, "siren", .06, .03, (-5.62, YS, 2.1), "Y", col="#eceae5", **PL)
    # 바깥 유리문
    glazing(p, "x", YS - .08, [-11.07, -10.02, -9.03], 0, H1, (2.05,))
    glass_door(p, "x", YS - .08, -11.0, -10.06, 0, 2.0, side=1)
    exit_sign(c, -10.05, YS + .2, H1, along="x")
    tactile(s, -10.9, -10.0, YS + .35, YS + .65)
    # 정수기
    q = root("Water", loc=(-1.3, YS, 0), rz=180)
    box(q, "body", (.46, .42, 1.22), (0, -.23, .02), col="#e9e9e6", fillet=.015, **PL)
    box(q, "nook", (.34, .02, .30), (0, -.437, .72), col="#54585e", **PL)
    box(q, "tray", (.30, .10, .02), (0, -.46, .70), col="#9b9d9f", **METAL)
    for sx in (-1, 1):
        box(q, "tap", (.03, .05, .05), (sx * .07, -.45, .93), col="#2c2e31", **PL)
    sheet(p, "wt_note", "x", YS + .455, .002, -1.44, -1.16, 1.06, 1.17, (), "paper", "#cfe0ea")
    solid(-1.55, YS, 0, -1.05, YS + .46, 1.24)
    sheet(p, "note", "x", YS, .006, -.75, -.42, 1.42, 1.72, (), "paper", "#e2e6ee")
    bx(p, "conduit", -.32, -.30, YS, YS + .02, .1, H1, "plain", "#e6e4de")
    # 안쪽 통로
    q = root("Passage")
    y1 = -6.4
    floor(q, [(-5.3, y1), (-3.5, y1), (-3.5, YS - .15), (-5.3, YS - .15)])
    ceiling(q, [(-5.3, y1), (-3.5, y1), (-3.5, YS - .15), (-5.3, YS - .15)], H1)
    solid(-5.3, y1, -.3, -3.5, YS, 0)
    wall(q, "y", (-5.3, -5.15), (y1, YS - .15), (0, H1), pos=SW)
    wall(q, "y", (-3.65, -3.5), (y1, YS - .15), (0, H1), [(-4.9, -4.0, -.02, 2.1)], neg=SW)
    wall(q, "x", (y1 - .15, y1), (-5.3, -3.5), (0, H1), [(-4.85, -3.95, -.02, 2.05)], pos=SW)
    sheet(q, "pd", "y", -3.62, .035, -4.9, -4.0, 0, 2.1, (), "glass", "#2b3a38"); solid(-3.64, -4.9, 0, -3.5, -4.0, 2.1)
    sheet(q, "pd", "x", y1 - .06, .035, -4.85, -3.95, 0, 2.05, (), "glass", "#12161c"); solid(-4.85, y1 - .1, 0, -3.95, y1, 2.05)
    led(q, -4.4, -4.4, H1, 14, along="y")
    probes(-5, -3.8, -6.2, -2.8, 0)
    # 천장 등·감지기
    for x in (-2.67, -6.68, -10.74, -14.79):
        led(c, x, -1.39, H1, 46)
    for x in (-4.7, -8.7, -12.7):
        detector(c, x, -1.1, H1); ring(c, x + .9, -1.6, H1, .1)
    probes(-15.9, -.2, -2.4, -.2, 0)


# ---------------------------------------------------------------- 계단실 (승강기를 감아 오른다)
def stairs():
    ZONE[0] = "hall"
    s, p, c = root("Stair"), root("StairProps"), root("StairCeil")
    TR = (XB - XA) / 9                                        # 2번째 계단 디딤 폭
    TOPZ = 8.25
    # 서쪽 외벽
    wall(s, "y", (X0 - .2, X0), (YS - .15, YE), (0, H1), [(-2.15, -.45, 1.04, 2.69)], pos=SW)
    wall(s, "y", (X0 - .2, X0), (YE, YN + .2), (-.1, TOPZ), pos=WHITE, skirt=(False, False))
    wall(s, "y", (X0 - .2, X0), (YS - .15, YE), (F2, F2 + H2), [(-2.15, -.45, F2 + 1.04, F2 + 2.4)], pos=SW)
    alu_window(p, "y", X0 - .13, 1, -2.15, -.45, 1.04, 2.69, 2, split=.5)
    alu_window(p, "y", X0 - .13, 1, -2.15, -.45, F2 + 1.04, F2 + 2.4, 2, split=.45)
    # 북쪽 외벽: 작은 창 2, 긴 창
    small = [(-15.95, -15.4, 1.5, 2.75), (-14.9, -14.35, 1.5, 2.75)]
    ribbon = (-16.0, -10.3, 4.45, 5.62)
    wall(s, "x", (YN, YN + .2), (X0 - .2, XC + .15), (-1.6, TOPZ), small + [ribbon], neg=WHITE, skirt=(False, False))
    for u0, u1, z0, z1 in small:
        alu_window(p, "x", YN + .13, -1, u0, u1, z0, z1, 1, split=.8, sill=False)
        solid(u0, YN, z0, u1, YN + .2, z1)
    glazing(p, "x", YN + .13, [-15.97, -14.55, -13.15, -11.75, -10.33], 4.45, 5.62, (4.95,), t=.06, col="#c5c9cd", glass="#4a3f3c")
    bx(p, "sill", -16.0, -10.3, YN - .02, YN + .12, 4.42, 4.45, "plain", "#2c2b2c")
    # 동쪽 벽 (아래: 지하로 내려가는 쪽, 위: 세 번째 계단)
    wall(s, "y", (XC, XC + .15), (.15, YN + .2), (-1.6, TOPZ), neg=WHITE, skirt=(False, False))
    bx(s, "skirt", XC - SKIRT, XC, 0, YE, 0, .09, "plain", BLACK)
    # 가운데 덩어리(승강기 통로)
    ev = (-12.9, -11.85)
    for z0, h in ((0, H1), (F2, H2)):
        wall(s, "x", (YE, YE + .15), (XA, XB), (z0, z0 + h), [(ev[0], ev[1], z0 - .02, z0 + 2.4)], neg=SW, col=False)
        elevator(p, z0)
    bx(s, "corebeam", XA, XB, YE, YE + .15, H1, F2, "paint", WHITE)
    bx(s, "corebeam", XA, XB, YE, YE + .15, F2 + H2, TOPZ, "paint", WHITE)
    bx(s, "core_w", XA, XA + .1, YE + .15, YC - .1, -.1, TOPZ, "paint", WHITE)
    bx(s, "core_n", XA, XB, YC - .1, YC, -1.6, TOPZ, "paint", WHITE); bx(s, "core_s", XA, XB, YE, YE + .15, -1.6, 0, "paint", WHITE)
    bx(s, "core_e", XB - .1, XB, YE + .15, YC - .1, -1.6, TOPZ, "paint", WHITE)
    solid(XA, YE, -1.6, XB, YC, TOPZ)
    # 계단 1: +Y
    flight(s, "y", X0, XA, YE, 0, 10, 1, .30)
    floor(s, [(X0, YC + .02), (XA + .01, YC + .02), (XA + .01, YN), (X0, YN)], 1.5, .2); solid(X0, YC, 1.2, XA, YN, 1.5)
    # 계단 2: +X
    flight(s, "x", YC, YN, XA, 1.5, 10, 1, TR)
    floor(s, [(XB + .02, YC - .01), (XC, YC - .01), (XC, YN), (XB + .02, YN)], 3.0, .2); solid(XB, YC, 2.75, XC, YN, 3.0)
    # 계단 3: -Y
    flight(s, "y", XB, XC, YC, 3.0, 8, -1, .30)
    Y3 = YC - 2.1                                             # 2층 바닥이 시작하는 줄
    # 점자 블록
    tactile(s, X0 + .3, XA - .3, .32, .62)
    for z, q0, q1 in ((1.5, (X0 + .3, XA - .1, 3.62, 3.92), (XA - .45, XA - .15, 3.92, 5.35)),
                      (3.0, (XB + .15, XB + .45, 3.7, 5.4), (XB + .45, XC - .3, 3.62, 3.92))):
        tactile(s, *q0, z); tactile(s, *q1, z)
    tactile(s, XB + .3, XC - .3, .85, 1.15, F2); tactile(s, X0 + .3, XA - .3, .32, .62, F2)
    # 벽 띠와 걸레받이: 코 선을 따라 기울어짐
    sloped(s, "y", X0, 1, [YE - .3, YC, YN], [0, 1.5, 1.5])
    sloped(s, "y", XA, -1, [YE, YC], [.15, 1.5])
    sloped(s, "x", YN, -1, [X0, XA - TR, XB, XC], [1.5, 1.5, 3.0, 3.0], [(o[0], o[1], 1.4, o[3]) for o in small])
    sloped(s, "x", YC, 1, [XA, XB], [1.65, 3.0])
    sloped(s, "y", XC, -1, [YN, YC + .3, Y3, 0], [3.0, 3.0, F2, F2])
    sloped(s, "y", XB, 1, [YC, Y3, YE], [3.15, F2, F2])
    # 손잡이 (양쪽)
    hr, o = .86, .07
    rail(p, [(X0 + o, YE - .28, hr), (X0 + o, YE + .02, hr + .08), (X0 + o, YC, 1.5 + hr), (X0 + o, YN - o, 1.5 + hr),
             (XA - .15, YN - o, 1.5 + hr), (XB, YN - o, 3 + hr), (XC - o, YN - o, 3 + hr), (XC - o, YC + .15, 3 + hr),
             (XC - o, Y3, F2 + hr), (XC - o, Y3 - .32, F2 + hr)])
    rail(p, [(XA - o, YE - .1, hr), (XA - o, YE + .05, hr + .1), (XA - o, YC + o, 1.5 + hr), (XA + .05, YC + o, 1.55 + hr),
             (XB + o, YC + o, 3 + hr), (XB + o, YC - .05, 3.05 + hr), (XB + o, Y3, F2 + hr), (XB + o, Y3 - .32, F2 + hr)])
    # 비상 조명
    for x, z in ((-15.15, 2.02), (-9.8, 3.52)):
        bx(p, "em", x - .09, x + .09, YN - .05, YN, z, z + .16, None, "#fdfdfa", emit=1.0, fin="PLASTIC")
    # 위층으로 이어지는 계단의 밑면과 2층 천장 가장자리
    bx(s, "edge", X0, XA, YE - .15, YE + .004, H1 + .006, F2 - .13, "paint", WHITE)
    flight(s, "y", X0, XA, YE, F2, 10, 1, .30, nose=True)
    bx(s, "landing3", X0, XA, YC, YN, F2 + 1.3, F2 + 1.5, "paint", WHITE)
    solid(X0, YC, F2 + 1.3, XA, YN, F2 + 1.5)
    slab_poly(s, "soffit", "x", YC, YN - YC, [(XA - .02, F2 + 1.5), (XB, F2 + 3.0), (XB, F2 + 2.8), (XA - .02, F2 + 1.3)], "paint", WHITE)
    bx(s, "lid", XB, XC, .85, YN, F2 + 2.8, F2 + 2.95, "paint", WHITE)
    bx(s, "lid2", X0, XA, .55, YN, TOPZ, TOPZ + .1, "paint", WHITE)
    bx(s, "lid2_wall", XA, XA + .1, YC, YN, F2 + 1.5, TOPZ, "paint", WHITE)
    bx(s, "drop", XB, XC, .78, .904, F2 + H2 + .006, F2 + 2.8, "paint", WHITE)
    bx(s, "drop2", X0, XA, .62, .754, F2 + H2 + .006, TOPZ, "paint", WHITE)
    led(c, (X0 + XA) / 2, 4.6, F2 + 1.3, 72, along="x"); led(c, (XB + XC) / 2, 4.5, F2 + 2.8, 105, along="x")
    # 지하로 내려가는 계단 (줄로 막음)
    flight(s, "y", XB, XC, YE + 2.1, -1.2, 8, -1, .30, nose=False)
    floor(s, [(XB, YE + 2.05), (XC, YE + 2.05), (XC, YN), (XB, YN)], -1.2, .2)
    patch(s, XB, XC, YE - .02, YE + .02)
    rail(p, [(XC - o, YE - .2, hr), (XC - o, YE + .05, hr), (XC - o, YE + 2.1, hr - 1.2)])
    slab_poly(s, "dskirt", "y", XC - SKIRT, SKIRT, [(YE, .09), (YE + 2.1, -1.11), (YE + 2.1, -1.4), (YE, -.2)], None, BLACK)
    tactile(s, XB + .3, XC - .3, .05, .35)
    q = root("Rope1"); stanchion(q, (XB + .2, YE - .06), (XC - .2, YE - .06)); solid(XB, YE - .1, 0, XC, YE, 2.2)
    q = root("Rope2"); stanchion(q, (X0 + .2, YE - .25), (XA - .2, YE - .25), F2); solid(X0, YE - .3, F2, XA, YE - .2, F2 + 2.2)
    probes(X0 + .2, XA - .2, .9, 5.5, 1.6, .8); probes(XA, XB, 3.6, 5.5, 2.4, .8); probes(XB + .2, XC - .2, .9, 5.5, 3.6, .8)
    probes(XB + .2, XC - .2, .9, 2.4, .0, .8, (.3, 1.2))
    # 2층 승강기 홀
    h = root("Hall2")
    floor(h, [(X0 - .1, YS - .15), (-8.2, YS - .15), (-8.2, .1), (XC, .1), (XC, Y3 - .02), (XB, Y3 - .02), (XB, YE + .1), (XA, YE + .1), (XA, YE),
              (X0 - .1, YE)], F2, .12)
    solid(X0 - .2, YS - .2, F2 - .3, -8.2, YE, F2); solid(XB, 0, F2 - .3, XC, Y3, F2)
    ceiling(h, [(X0 - .1, YS - .15), (-8.2, YS - .15), (-8.2, .9), (XB, .9), (XB, YE + .05), (X0 - .1, YE + .05)], F2 + H2)
    for x in (-13.5, -11.2):
        patch(h, x - .18, x + .18, YS, YE, F2)
    tall = [(-9.45, -8.9, F2 + .84, F2 + 2.4), (-10.55, -10.0, F2 + .84, F2 + 2.4)]
    wall(h, "x", (YS - .2, YS), (X0, -8.2), (F2, F2 + H2), tall, pos=SW)
    for t in tall:
        alu_window(h, "x", YS - .14, 1, *t, 1, split=.62)
    bx(h, "pier", XC, -8.28, 0, .15, F2, F2 + H2, "paint", WHITE, sol=True)
    sheet(h, "pier_band", "x", -SKIN, SKIN, XC, -8.28, F2, F2 + BAND, (), "paint", SKY)
    sheet(h, "pier_skirt", "x", -SKIRT, SKIRT, XC, -8.28, F2, F2 + .09, (), "plain", BLACK)
    for y0, y1 in ((YS, YS + .06), (-.06, 0)):                # 금속 틀 개구부
        bx(h, "jamb", -8.28, -8.12, y0, y1, F2, F2 + H2, "metal", "#b7b4aa", sol=True)
    bx(h, "header", -8.28, -8.12, YS, 0, F2 + H2 - .09, F2 + H2, "metal", "#b7b4aa")
    led(h, -14.6, -1.2, F2 + H2, 56); led(h, -10.4, -1.2, F2 + H2, 56)
    for x in (-12.4, -9.2):
        detector(h, x, -1.9, F2 + H2)
    probes(X0 + .2, -8.3, -2.4, .5, F2)


# ---------------------------------------------------------------- 2층 복도
ROOMS2 = [(0.0, 9.05, None), (9.05, 16.4, "c31"), (16.4, 24.2, "c32"), (24.2, 32.3, "c33")]
S_DOORS = [1.2, 8.25, 9.85, 15.6, 17.16, 23.4, 25.0, 31.4]
N_DOORS = [1.0, 8.25, 9.85, 15.6, 17.16, 31.4]
XE = 32.3


def windows_between(d0, d1, n=2, w=1.55):
    lo, hi = d0 + .57, d1 - .57
    g = (hi - lo - n * w) / (n + 1)
    return [lo + g + w / 2 + i * (w + g) for i in range(n)]


def corridor2(rooms):
    ZONE[0] = "corr2"
    s, c, p = root("Corr2"), root("Corr2Ceil"), root("Corr2Props")
    z, ZC = F2, F2 + H2
    floor(s, [(-8.2, YS - .15), (XE + .1, YS - .15), (XE + .1, .15), (0, .15), (0, .7), (-8.05, .7), (-8.05, .1), (-8.2, .1)], z, .12)
    ceiling(c, [(-8.2, YS - .15), (XE + .1, YS - .15), (XE + .1, .15), (0, .15), (0, .75), (-8.2, .75)], ZC)
    solid(-8.2, YS - .2, z - .3, XE + .1, .8, z); solid(-8.2, YS - .2, ZC, XE + .1, .8, ZC + .2)
    for i in range(11):
        x = -4.78 + 3.83 * i
        if x < XE - .5:
            patch(s, x - .18, x + .18, YS, .6 if x < 0 else 0, z)
    # 남벽
    swin = [x for a, b in ((1.2, 8.25), (9.85, 15.6), (17.16, 23.4), (25.0, 31.4)) for x in windows_between(a, b)]
    ops = [door_ops(x, z, H2) for x in S_DOORS] + [(x - .775, x + .775, z + 1.12, z + 2.4) for x in swin] + \
          [(-5.7, -4.0, z - .02, ZC + .1)]
    wall(s, "x", (YS - .15, YS), (-8.2, XE), (z, ZC), ops, pos=LW)
    room_of = lambda x: next(n for a, b, n in ROOMS2 if a <= x <= b)  # noqa: E731
    for i, x in enumerate(S_DOORS):
        r = room_of(x)
        wood_door(p, x, YS, 1, z, H2, room=f"{r}_{i % 2}" if r in rooms else None, sign_side=1 if i in (2, 4, 6) else 0)
    for x in swin:
        wood_window(p, x, YS, 1, 1.12, 2.4, base=z, clear=room_of(x) in rooms)
    # 북벽
    nwin = [x for a, b in ((1.0, 8.25), (9.85, 15.6)) for x in windows_between(a, b)] + windows_between(17.16, 31.4, 4)
    ops = [door_ops(x, z, H2) for x in N_DOORS] + [(x - .775, x + .775, z + 1.12, z + 2.4) for x in nwin]
    wall(s, "x", (0, .15), (0, XE), (z, ZC), ops, neg=LW)
    for i, x in enumerate(N_DOORS):
        r = "study" if i >= 4 else None
        wood_door(p, x, 0, -1, z, H2, room=f"study_{i - 4}" if r in rooms else None, sign_side=-1 if i in (1, 3) else 0)
    for x in nwin:
        wood_window(p, x, 0, -1, 1.12, 2.4, base=z, clear="study" in rooms and x > 16.4)
    # 동쪽 끝 벽: 회색 문, 소화전
    wall(s, "y", (XE, XE + .15), (YS - .15, .15), (z, ZC), neg=LW)
    e = root("EastEnd")
    sheet(e, "gdoor", "y", XE - .03, .03, -1.05, -.15, z + .01, z + 2.1, (), "paint", "#dcdad2")
    sheet(e, "gdoor_in", "y", XE - .034, .004, -1.0, -.2, z + .06, z + 2.05, (), "paint", "#e2e0d9")
    cyl(e, "gknob", .022, .05, (XE - .08, -.96, z + 1.0), "X", col="#cfcac0", **METAL)
    sheet(e, "gnote", "y", XE - .036, .002, -.75, -.45, z + 1.25, z + 1.5, (), "paper", "#e3c53a")
    hydrant(e, "y", XE, -1, -2.35, -1.7, z + .2, z + 1.42)
    # 유리벽 쪽 (서쪽)
    bx(s, "npier", -8.2, -7.9, 0, .8, z, ZC, "paint", WHITE, sol=True)
    for q in (dict(axis="y", c0=-7.9, a0=0, a1=.6), dict(axis="x", c0=-SKIN, a0=-8.12, a1=-7.9)):
        sheet(s, "pband", q["axis"], q["c0"], SKIN, q["a0"], q["a1"], z, z + BAND, (), "paint", LIME)
        sheet(s, "pskirt", q["axis"], q["c0"] if q["axis"] == "y" else -SKIRT, SKIRT, q["a0"], q["a1"], z, z + .09, (), "plain", BLACK)
    bx(s, "epier", 0, .15, 0, .8, z, ZC, "paint", WHITE)
    sheet(s, "epband", "y", -SKIN, SKIN, 0, .6, z, z + BAND, (), "paint", LIME)
    sheet(s, "epskirt", "y", -SKIRT, SKIRT, 0, .6, z, z + .09, (), "plain", BLACK)
    solid(-.02, 0, z, .15, .8, ZC)
    glazing(p, "x", .65, [-7.86, -6.35, -5.2, -3.42, -1.75, -.04], z, ZC, (z + 1.0, z + 2.05), glass="#10161f")
    glass_door(p, "x", .65, -5.16, -3.46, z, 2.0)
    # 높은 탁자와 의자
    for x in (-1.55, -2.65):
        q = root("HighTable", loc=(x, .28, z))
        k.tx(box(q, "top", (.9, .42, .03), (0, 0, .98), col="#7d5a45", fin="WOOD"), "wood")
        for sx in (-1, 1):
            box(q, "leg", (.04, .36, .98), (sx * .38, 0, 0), col="#26272a", **PL)
        for sx in (-.22, .22):
            cyl(q, "stool", .16, .04, (sx, -.42, .66), "Z", col="#26272a", fillet=.01, **PL)
            cyl(q, "stool_p", .022, .64, (sx, -.42, .02), "Z", col="#9b9da0", **METAL)
            cyl(q, "stool_b", .17, .02, (sx, -.42, 0), "Z", col="#26272a", **PL)
        solid(x - .46, -.32, z, x + .46, .5, z + 1.0)
    # 남쪽: 소화전, 제어판, 안쪽 공간, 게시판
    hydrant(p, "x", YS, 1, -6.95, -6.3, z + .2, z + 1.42)
    sheet(p, "panel", "x", YS, .07, -7.68, -7.36, z + 1.15, z + 1.55, (), "plain", "#e4e2da")
    sheet(p, "panel_s", "x", YS + .07, .003, -7.6, -7.44, z + 1.36, z + 1.48, (), "plain", "#7f8f96")
    cyl(p, "siren", .06, .03, (-6.4, YS, z + 1.95), "Y", col="#eceae5", **PL)
    sign(p, -5.8, YS, z + 1.95, 1)
    q = root("Recess2")
    ry = YS - 1.6
    floor(q, [(-5.85, ry - .1), (-3.85, ry - .1), (-3.85, YS - .15), (-5.85, YS - .15)], z, .12)
    ceiling(q, [(-5.85, ry - .1), (-3.85, ry - .1), (-3.85, YS - .15), (-5.85, YS - .15)], ZC); solid(-5.85, ry - .1, z - .3, -3.85, YS, z)
    wall(q, "x", (ry - .15, ry), (-5.85, -3.85), (z, ZC), pos=LW)
    wall(q, "y", (-5.85, -5.7), (ry, YS - .15), (z, ZC), pos=LW); wall(q, "y", (-4.0, -3.85), (ry, YS - .15), (z, ZC), neg=LW)
    sheet(q, "rdoor", "x", ry, .03, -5.0, -4.2, z + .01, z + 2.0, (), "paint", "#d3d2ca")
    cyl(q, "rknob", .022, .05, (-4.3, ry + .03, z + 1.0), "Y", col="#cfcac0", **METAL)
    sheet(q, "rdark", "y", -5.7 + .001, .03, ry + .25, ry + 1.2, z + .01, z + 2.1, (), "glass", "#1c2322")
    sheet(p, "board_rim", "x", YS, .03, -3.75, -1.15, z + .95, z + 2.1, (), "plain", "#e0852f")
    sheet(p, "board", "x", YS + .03, .004, -3.62, -1.28, z + 1.05, z + 1.98, (), "poster", "#c9dce0")
    sheet(p, "vent", "x", YS, .012, -2.75, -2.45, z + .28, z + .78, (), "metal", "#9d9a92")
    sheet(p, "gdoor2", "x", YS, .02, -.95, -.15, z + .01, z + 1.95, (), "paint", "#dedcd4")
    sheet(p, "poster2", "x", YS, .012, .15, .55, z + 1.25, z + 1.6, (), "plain", "#3fae4e")
    sheet(p, "poster2", "x", YS + .012, .003, .19, .51, z + 1.29, z + 1.56, (), "paper", "#bfe0ea")
    # 복사기·책장(3학년실 앞), 긴 책상, 안내문
    bx(p, "shelf", 2.0, 2.9, YS + .01, YS + .36, z, z + 1.02, "wood", "#b99468", sol=True)
    for i in range(3):
        bx(p, "books", 2.05, 2.85, YS + .355, YS + .365, z + .08 + i * .32, z + .32 + i * .32, "poster", "#8f8274")
    bx(p, "copier", 3.15, 3.75, YS + .02, YS + .62, z, z + .95, "plain", "#d5d6d6", sol=True)
    bx(p, "copier_t", 3.15, 3.75, YS + .02, YS + .62, z + .95, z + 1.08, "plain", "#3a3d42")
    for x, w in ((5.6, 1.5), (12.0, 1.5), (13.6, 1.5), (19.4, 1.5), (21.0, 1.5), (27.2, 1.5), (28.8, 1.5)):
        bench(p, x, YS, 1, w, z)
    for x, w in ((3.2, 1.5), (5.2, 1.5), (12.0, 1.5), (13.6, 1.5), (20.6, 1.5), (23.0, 1.5), (26.2, 1.5)):
        bench(p, x, 0, -1, w, z, "#cbaa86")
    for x in (7.25, 14.75, 22.5, 30.5):
        sheet(p, "note", "x", YS, .004, x - .16, x + .16, z + 1.35, z + 1.75, (), "paper", "#efeee9")
    for x in (6.95, 14.6, 30.2):
        sheet(p, "note", "x", -.004, .004, x - .2, x + .2, z + 1.4, z + 1.7, (), "paper", "#efeee9")
    # 천장
    for i in range(10):
        x = -4.0 + 3.7 * i
        led(c, x, -1.35, ZC, 46)
        if i % 2:
            detector(c, x + 1.6, -1.0, ZC)
        else:
            ring(c, x + 1.5, -1.6, ZC, .1)
    exit_sign(c, -7.55, -1.3, ZC); exit_sign(c, XE - .6, -.6, ZC)
    probes(-8, XE - .2, -2.4, -.1, z); probes(-7.7, -.3, 0, .5, z); probes(-5.5, -4.2, ry + .2, YS, z)


# ---------------------------------------------------------------- 강당
def auditorium():
    import auditorium as A
    ZONE[0] = "aud"
    before = set(bpy.data.objects)
    real, k.wall = k.wall, lambda a, name, *r, **q: None if name == "W_back" else real(a, name, *r, **q)
    pad, k.padded_door = k.padded_door, lambda a: None
    A.build(k)
    k.wall, k.padded_door = real, pad
    e = root("Aud", loc=(AUDW + 23.925, -11.285, -A.TOP), rz=90)
    for o in list(set(bpy.data.objects) - before - {e}):
        if o.parent is None and o.type == "EMPTY":
            o.parent = e
        elif o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)
    for o in list(e.children_recursive):
        if o.name.startswith("Door") and o.type == "EMPTY":
            bpy.data.objects.remove(o, do_unlink=True)
    ops = [(y - .92, y + .92, -.02, 2.22) for y in (4.115, 1.715, -4.285, -6.685)]
    w = root("AudBack")
    sheet(w, "skin", "y", AUDW - .004, SKIN * 2, -11.3, 8.75, 0, 3.2, ops, "paint", A.WALL)
    sheet(w, "skirt", "y", AUDW, SKIRT, -11.3, 8.75, 0, .09, ops, "plain", BLACK)
    # 조명: 매입등 자리에서 비춤
    T = lambda x, y, z: (AUDW + 23.925 - y, -11.285 + x, z - A.TOP)  # noqa: E731
    for x, y in A.LEDS:
        lamp("LA", T(x, y, A.CH - .03), 92, 1.2, .3)
    for x in (6.0, 14.0):
        lamp("LS", T(x, 2.4, A.CH - .1), 120, 2.0, 2.0)
    # 충돌: 바닥·단·벽·무대·좌석
    def S(x0, x1, y0, y1, z0, z1):
        a, b = T(x0, y0, z0), T(x1, y1, z1)
        solid(*a, *b)
    S(-.1, A.W + .1, -.1, A.D - .01, -.3, 0); S(0, A.W, 0, A.D, A.CH, A.CH + .2)
    for n in range(1, A.NROWS - A.FLAT_ROWS + 1):
        y0 = A.ROW0 - .1 + A.PITCH * (n + A.FLAT_ROWS - 1)
        S(0, A.W, y0, A.D, A.RISE * (n - 1), A.RISE * n)
    S(-.1, .075, 0, A.D, 0, A.CH); S(A.W - .075, A.W + .1, 0, A.D, 0, A.CH); S(0, A.W, -.1, .075, 0, A.CH)
    S(3, 17, .07, 3.98, 0, .6)
    for x0 in (A.WING, A.W - A.WING - 1.4):
        S(x0, x0 + 1.4, 3.9, 4.4, 0, .4); S(x0, x0 + 1.4, 4.4, 4.8, 0, .2)
    for x0 in (0, A.W - A.WING):
        S(x0, x0 + A.WING, 0, 3.98, 0, A.CH)
    S(5.0, 5.8, 2.6, 3.2, .6, 1.75); S(13.7, 15.5, 1.25, 1.75, .6, 1.35)
    for r in range(A.NROWS):
        y, z = A.ROW0 + A.PITCH * r, A.RISE * max(0, r - A.FLAT_ROWS + 1)
        for x0, n in A.BLOCKS:
            S(x0, x0 + A.SW * n, y + .12, y + .7, z, z + .95)
    for x in (5.78, 14.22):
        for y in (9.3, 17.9):
            S(x - .3, x + .3, y - .3, y + .3, 0, A.CH)
    x0, y0 = AUDW + .2, -11.1
    for i in range(3):
        for j in range(3):
            pass
    for yy in (22.5, 20, 17, 14, 11, 8, 6, 5):
        z = A.tier_z(yy) - A.TOP
        for xx in (.8, 3, 5.5, 6.2, 8, 10, 12, 14, 16.5, 19.3):
            for h in (.35, 1.5, 2.4):
                PROBES.append((*T(xx, yy, 0)[:2], z + h))
    for xx in (4, 7, 10, 13, 16):
        for h in (.4, 1.5, 3):
            PROBES.append((*T(xx, 2.5, 0)[:2], .6 - A.TOP + h))


# ---------------------------------------------------------------- 2층 방 (복도 문을 열고 들어간다)
MINT, HR = "#d3efe5", 2.7


def room_shell(a, x0, x1, y0, y1, corr, ends=(True, True), wins=(), doors=(), glass_ops=(), endcol=(MINT, MINT)):
    """방 하나의 바닥·천장·벽. corr = 복도 쪽 벽이 있는 변(+1: y1, -1: y0). 복도 벽 속은 복도 구역에서 이미 만들었으므로 안쪽 면만 붙인다"""
    z, top = F2, F2 + HR
    xa, xb = x0 + .075, x1 - .075
    floor(a, [(xa, y0 - .1 if corr > 0 else y0), (xb, y0 - .1 if corr > 0 else y0), (xb, y1 if corr > 0 else y1 + .1), (xa, y1 if corr > 0 else y1 + .1)], z, .12)
    ceiling(a, [(x0, y0 - .1), (x1, y0 - .1), (x1, y1 + .1), (x0, y1 + .1)], top)
    solid(x0, y0 - .2, z - .3, x1, y1 + .2 if corr < 0 else y1, z); solid(x0, y0 - .2, top, x1, y1 + .2, top + .2)
    for q, c, sd in ((ends[0], x0, "pos"), (ends[1], x1, "neg")):
        if q:
            wall(a, "y", (c - .075, c + .075), (y0 - (.2 if corr > 0 else .1), y1 + (.1 if corr > 0 else .2)), (z, top), **{sd: MINT})
    yo = y0 if corr > 0 else y1                               # 바깥 창 벽
    lo, hi = (yo - .2, yo) if corr > 0 else (yo, yo + .2)
    wall(a, "x", (lo, hi), (xa, xb), (z, top), wins, **{"pos" if corr > 0 else "neg": MINT})
    for w in wins:
        alu_window(a, "x", yo - corr * .13, corr, *w, 4, split=.42)
    yc, ops = (y1 if corr > 0 else y0), [door_ops(x, z, H2) for x in doors] + list(glass_ops)
    sheet(a, "skin", "x", yc - SKIN if corr > 0 else yc, SKIN, xa, xb, z, top, ops, "paint", MINT)
    sheet(a, "skirt", "x", yc - SKIRT if corr > 0 else yc, SKIRT, xa, xb, z, z + .09, ops, "plain", BLACK)
    sheet(a, "toptrim", "x", yc - SKIRT if corr > 0 else yc, SKIRT, xa, xb, top - .022, top, (), "plain", "#35373a")
    probes(xa + .3, xb - .3, y0 + .3, y1 - .3, z)


def fan(a, x, y, zc):
    """천장 선풍기: 받침, 모터, 날개 셋, 철망"""
    if "fan" in MADE:
        return clone(MADE["fan"], a, (x, y, zc), 0)
    e = MADE["fan"] = place(asm("Fan", a), (x, y, zc))
    k.box(e, "base", (.24, .24, .02), (0, 0, -.02), col="#d8d9d6", **PL)
    k.cyl(e, "stem", .025, .1, (0, 0, -.12), "Z", col="#b9bbb8", **METAL)
    k.cyl(e, "motor", .075, .12, (0, 0, -.24), "Z", col="#d3d5d2", **PL)
    for i in range(3):
        b = place(asm("Blade", e), (0, 0, -.31), 120 * i)
        k.box(b, "blade", (.17, .11, .006), (.13, 0, 0), col="#aeb6ba", **PL)
    for r in (.10, .16, .22, .28):
        part(e, "ring", [C(r), C(r - .005)], .006, loc=(0, 0, -.36), col="#9fa3a4", **METAL)
    for i in range(6):
        b = place(asm("Wire", e), (0, 0, -.36), 60 * i)
        k.box(b, "wire", (.28, .005, .005), (.14, 0, 0), col="#9fa3a4", **METAL)


def cut_corners(w, h, r, c=(0, 0), low=True):
    """모서리를 둥글린 사각형 (모서리마다 세 토막)"""
    out = []
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        if sy < 0 and not low:
            out.append((c[0] + sx * w / 2, c[1] - h / 2)); continue
        for t in (0, 30, 60, 90):
            a = math.radians(a0 + t)
            out.append((c[0] + sx * (w / 2 - r) + r * math.cos(a), c[1] + sy * (h / 2 - r) + r * math.sin(a)))
    return poly(out)


MADE = {}


def desk(a, x, y, z):
    """높낮이 조절 책상과 연두색 의자 한 벌. 학생은 -X(칠판)를 본다"""
    if "desk" in MADE:
        return clone(MADE["desk"], a, (x, y, z), -90)
    e = MADE["desk"] = place(asm("Desk", a), (x, y, z), -90)
    LEG = dict(col="#a9aeb1", **PL)
    tx(part(e, "top", cut_corners(.66, .46, .03), .022, loc=(0, 0, .705), col="#e0c39d", fin="WOOD"), "wood")
    k.box(e, "tray", (.50, .32, .085), (0, -.03, .62), col="#8d9295", **PL)
    part(e, "posts", [R(.042, .062, (sx * .28, 0)) for sx in (-1, 1)], .42, loc=(0, 0, .285), **LEG)
    part(e, "sleeves", [R(.056, .078, (sx * .28, 0)) for sx in (-1, 1)], .30, loc=(0, 0, .035), col="#8b9093", **PL)
    part(e, "feet", [R(.05, .46, (sx * .28, .02)) for sx in (-1, 1)], .035, loc=(0, 0, 0), **LEG)
    k.box(e, "bar", (.51, .03, .05), (0, -.02, .20), **LEG)
    SEAT = dict(col="#a4cb3a", **PL)
    part(e, "seat", cut_corners(.41, .40, .07, (0, .52)), .022, loc=(0, 0, .43), **SEAT)
    part(e, "back", cut_corners(.40, .30, .09, (0, .69), low=False), .022, loc=(0, .72, 0), plane="XZ",
         cuts=[{"plane": "XZ", "shapes": [R(.13, .028, (0, .775))], "offset": -.02, "depth": .06}], **SEAT)
    part(e, "legs", [R(.02, .02, (sx * .175, .52 + sy * .16)) for sx in (-1, 1) for sy in (-1, 1)], .43, loc=(0, 0, 0), **LEG)
    part(e, "stay", [R(.018, .018, (sx * .15, .711)) for sx in (-1, 1)], .22, loc=(0, 0, .43), **LEG)
    part(e, "skid", [R(.02, .34, (sx * .175, .52)) for sx in (-1, 1)], .02, loc=(0, 0, 0), **LEG)


def clone(e, parent, loc, rz):
    """이미 만든 물건을 그대로 하나 더 (모양은 공유)"""
    n = place(asm(e.name.split(".")[0], parent), loc, rz)

    def deep(src, dst):
        for o in src.children:
            c = o.copy(); bpy.context.scene.collection.objects.link(c); c.parent = dst
            deep(o, c)
    deep(e, n)
    return n


def classrooms():
    """3-1, 3-2, 3-3: 칠판은 서쪽, 사물함은 동쪽, 복도는 북쪽 (영상 3분 48초, 5분 36초, 6분 6초)"""
    y1, z = YS - .15, F2
    y0, top = y1 - 7.2, z + HR
    swin = [x for a, b in ((9.85, 15.6), (17.16, 23.4), (25.0, 31.4)) for x in windows_between(a, b)]
    for n, (x0, x1, rid) in enumerate(ROOMS2[1:]):
        ZONE[0] = rid
        a, p = root("Room_" + rid), root("Things_" + rid)
        L = x1 - x0
        ww = [(x0 + L * f - 1.35, x0 + L * f + 1.35, z + .98, z + 2.35) for f in (.28, .72)]
        gl = [(x - .775, x + .775, z + 1.12, z + 2.4) for x in swin if x0 < x < x1]
        room_shell(a, x0, x1, y0, y1, 1, wins=ww, doors=[x for x in S_DOORS if x0 < x < x1], glass_ops=gl)
        for j, w in enumerate(ww):                            # 하늘색 천 가리개
            m = (w[0] + w[1]) / 2
            sheet(p, "blind", "x", y0 + .035, .006, w[0] - .05, m - .01, w[3] - (1.0, .62)[j], w[3] + .1, (), "fabric", "#a9dcdc")
            sheet(p, "blind", "x", y0 + .035, .006, m + .01, w[1] + .05, w[3] - (.7, 1.15)[j], w[3] + .1, (), "fabric", "#a9dcdc")
            cyl(p, "bar", .018, 2.7, (w[0], y0 + .1, z + 1.12), "X", col="#b8bcbf", **METAL)
        xa, xb = x0 + .075 + SKIN, x1 - .075 - SKIN
        # 칠판 벽
        b = place(asm("Board", p), (xa, y0 + 3.35, z), 90)
        k.plate(b, "frame", 4.90, 1.30, .03, z=1.45, col=k.ALU, **k.METAL)
        k.tx(k.plate(b, "board", 4.80, 1.20, .036, z=1.45, col="#22613f", rough=.85, **k.PL), "paint")
        k.box(b, "tray", (4.80, .08, .02), (0, -.07, .80), col=k.ALU, **k.METAL)
        for sx in (-2.62, 2.62):
            k.box(b, "spk", (.20, .20, .30), (sx, -.12, 2.12), col="#18191a", rough=.6, **k.PL)
        k.cyl(b, "clock_rim", .16, .028, (.25, -.03, 2.33), "Y", col="#33363a", **k.PL)
        k.cyl(b, "clock", .145, .032, (.25, -.034, 2.33), "Y", col="#f4f4f0", **k.PL)
        k.box(b, "hand", (.012, .004, .1), (.25, -.04, 2.33), col="#222222", **k.PL)
        k.box(b, "hand", (.08, .004, .012), (.29, -.04, 2.325), col="#222222", **k.PL)
        k.box(b, "beamer", (.34, .42, .13), (-.35, -.22, 2.26), col="#f0f0ed", **k.PL)
        k.box(b, "case", (2.5, .1, .1), (-1.25, -.14, HR - .13), col="#f0f0ed", **k.PL)
        k.box(b, "note", (.2, .004, .27), (-.7, -.04, 1.5), col="#f3f2ee", **k.PL)
        k.box(b, "tube", (3.6, .06, .05), (.1, -.95, HR - .2), col="#ffffff", emit=2.0, **k.PL)
        for sx in (-1.4, .1, 1.6):
            k.box(b, "tube_arm", (.04, .04, .15), (sx, -.95, HR - .15), col="#9b9e9f", **k.METAL)
        lamp("LB", (xa + .95, y0 + 3.45, top - .22), 16, .08, 3.4)
        # 뒷벽: 게시판과 사물함
        b = place(asm("Back", p), (xb, y0 + 4.85, z), -90)
        k.plate(b, "frame", 2.60, 1.25, .02, z=1.55, col="#2350b8", rough=.5, **k.PL)
        k.tx(k.plate(b, "felt", 2.44, 1.00, .026, z=1.50, col="#8b9197", rough=.9, fin="FABRIC"), "fabric")
        k.plate(b, "papers", .3, .4, .028, z=1.5, shapes=[R(.34, .26, (-.95, .05)), R(.36, .46, (.85, 0))], col="#f3f1ea", **k.PL)
        b = place(asm("Lockers", p), (xb, y0 + 1.75, z), -90)
        k.tx(k.box(b, "body", (2.72, .45, 1.76), (0, -.225, 0), col="#b8925f", rough=.5, fin="WOOD"), "wood")
        cells = [(-1.155 + i * .385, .455 + j * .86) for i in range(7) for j in range(2)]
        k.tx(k.plate(b, "doors", 1, 1, .014, y=-.45, shapes=[R(.365, .83, q) for q in cells], col="#cca878", rough=.45, fin="WOOD"), "wood")
        k.plate(b, "handles", 1, 1, .012, y=-.464, shapes=[R(.035, .07, (px - .13, pz + (.25 if pz > 1 else -.25))) for px, pz in cells], col="#dfe2e3", **k.PL)
        solid(xb - .47, y0 + .38, z, xb, y0 + 3.12, z + 1.76)
        # 복도 쪽 벽: 개수대, 거울, 일정표, 회색 함
        d0, d1 = [x for x in S_DOORS if x0 < x < x1]
        b = place(asm("Sink", p), (d1 - 1.28, y1 - SKIN, z), 0)
        k.box(b, "cabinet", (1.20, .55, .80), (0, -.275, 0), col="#eeeeea", rough=.4, **k.PL)
        for sx in (-.3, .3):
            k.box(b, "leaf", (.56, .012, .66), (sx, -.556, .08), col="#f6f6f3", **k.PL)
        k.box(b, "top", (1.24, .58, .04), (0, -.29, .80), col=k.STEEL, **k.METAL)
        k.box(b, "basin", (.55, .36, .004), (.2, -.29, .84), col="#7f8486", rough=.3, **k.METAL)
        k.cyl(b, "faucet", .015, .25, (.2, -.08, .84), "Z", col=k.CHROME, **k.METAL)
        k.cyl(b, "spout", .012, .16, (.2, -.23, 1.08), "Y", col=k.CHROME, **k.METAL)
        solid(d1 - 1.9, y1 - .58, z, d1 - .66, y1, z + .84)
        b = place(asm("Wall", p), (0, y1 - SKIN, z), 0)
        k.tx(k.plate(b, "mirror", .30, .46, .012, x=d1 - .78, z=1.55, col="#aab6b8", **k.PL), "metal")
        mid = sum((q[0] + q[1]) / 2 for q in gl) / 2
        k.plate(b, "plan", .62, .56, .014, x=mid, z=1.62, col="#f4f5f3", **k.PL)
        k.plate(b, "plan_bar", .60, .07, .016, x=mid, z=1.86, col="#c25050", **k.PL)
        k.plate(b, "plan_lines", 1, 1, .016, x=mid, z=1.58, shapes=[R(.56, .006, (0, -.2 + .09 * i)) for i in range(5)] + [R(.006, .4, (-.24 + .12 * i, -.02)) for i in range(5)], col="#8d9296", **k.PL)
        k.box(b, "box", (.32, .14, .42), (d0 + .86, -.07, 1.32), col="#cdc9bd", **k.PL)
        k.plate(b, "switch", .12, .2, .012, x=d0 + .66, z=1.25, col="#eeeeea", **k.PL)
        # 전자 교탁
        b = place(asm("Lectern", p), (xa + 1.05, y0 + 1.05, z), 90)
        k.box(b, "body", (.72, .58, .94), (0, 0, 0), col="#f1f0ea", rough=.4, **k.PL)
        k.box(b, "side", (.735, .3, .7), (0, .06, .12), col="#1d1f21", **k.PL)
        k.box(b, "top", (.80, .64, .05), (0, 0, .94), col="#3a3d40", rough=.4, **k.PL)
        solid(xa + .72, y0 + .64, z, xa + 1.38, y0 + 1.46, z + .99)
        # 천장
        for fx in (.2, .5, .8):
            for fy in (1.75, 5.35):
                led(p, x0 + L * fx, y0 + fy, top, 36)
        ac(p, x0 + L * .5, y0 + 3.55, top)
        for fx in (.35, .74):
            for fy in (1.6, 5.7):
                fan(p, x0 + L * fx, y0 + fy + .35, top)
        # 책상 네 줄 다섯 칸
        f = asm("Desks", p)
        for r in range(3):                                    # 영상처럼 넉넉하게 세 줄 네 칸
            for c in range(4):
                dx, dy = xa + 2.05 + 1.3 * r, y0 + 1.0 + 1.36 * c
                desk(f, dx, dy, z)
                solid(dx - .23, dy - .33, z, dx + .23, dy + .33, z + .73); solid(dx + .28, dy - .2, z, dx + .72, dy + .2, z + .83)


def study():
    """자습실: 양면 칸막이 책상 다섯 줄 (영상 4분 30초). 원래 모델을 180도 돌려 복도 북쪽에 놓는다"""
    import studyhall as ST
    ZONE[0] = "study"
    x0, x1, y0, y1, z = 16.4, XE, .15, 9.15, F2
    ST.L, ST.W, ST.ROW_XS = x1 - x0 - .15, 9.0, (3.3, 5.85, 8.4, 10.95, 13.5)
    k.H, keep = HR, k.H
    old = k.wall, ST.door, ST.grid_window
    k.wall, ST.door, ST.grid_window = (lambda *a, **b: None), (lambda *a: None), (lambda *a, **b: None)
    before = set(bpy.data.objects)
    ST.build(k)
    (k.wall, ST.door, ST.grid_window), k.H = old, keep
    e = root("Study", loc=(x1 - .075, y0 + 9.0, z), rz=180)
    for o in list(set(bpy.data.objects) - before - {e}):
        if o.type in ("LIGHT", "CAMERA") or o.name.startswith(("Room.floor", "Ceiling.slab")):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.parent is None and o.type == "EMPTY":
            o.parent = e
    X, Y = (lambda v: x1 - .075 - v), (lambda v: y0 + 9.0 - v)
    a = root("Room_study")
    ww = [(X(v) - 1.6, X(v) + 1.6, z + .9, z + 2.4) for v in (2.5, 6.2, 9.9, 13.6)]
    gl = [(v - .775, v + .775, z + 1.12, z + 2.4) for v in windows_between(17.16, 31.4, 4)]
    room_shell(a, x0, x1, y0, y1, -1, wins=ww, doors=[17.16, 31.4], glass_ops=gl)
    for v in (1.8, 4.95, 8.1, 11.25, 14.2):
        for w in (1.6, 4.5, 7.4):
            lamp("LS", (X(v), Y(w), z + HR - .04), 32, 1.2, .3)
    solid(X(.42), Y(7.4), z, X(0), Y(1.0), z + .8)
    for r in ST.ROW_XS:
        solid(X(r + .63), Y(6.62), z, X(r - .63), Y(.98), z + 1.2); solid(X(r + 1.0), Y(6.5), z, X(r - 1.0), Y(1.1), z + .85)
    for v in (3.2, 5.9, 8.6, 11.3):
        solid(X(v + .9), Y(8.98), z, X(v - .9), Y(8.36), z + .74)


# ---------------------------------------------------------------- 카메라 (영상과 같은 자리)
def cameras():
    E = 1.84
    fr = {"t0": (5.13, -3.34, E), "t114": (7.04, 1.89, E), "t132": (1.76, -.34, E), "t138": (-5.33, -1.17, E),
          "t144": (-12.58, -1.2, E), "t150": (-15.0, 1.9, 2.45), "t162": (-13.3, 4.5, 3.5), "t168": (-10.0, 4.7, 4.85),
          "t174": (-9.8, 2.2, 5.6), "t180": (-8.3, -1.2, F2 + E), "t186": (-5.6, -1.3, F2 + E), "t438": (1.0, -1.4, F2 + E),
          "t348": (14.5, -1.4, F2 + E), "a1": (13.5, -9.5, 1.6), "a2": (28.0, -1.2, .4), "o1": (5.6, -6.9, 1.6)}
    look = {"t0": (0, 90, 180, 270), "t114": (0, 90, 180, 270), "t132": (0, 90, 180, 270), "t138": (0, 90, 180, 270),
            "t144": (0, 90, 180, 270), "t150": (90, 180, 270), "t162": (0, 90), "t168": (0, 180, 270), "t174": (0, 270),
            "t180": (0, 90, 180, 270), "t186": (90, 180, 270), "t438": (0, 180), "t348": (0, 180), "a1": (30,), "a2": (180,), "o1": (240,)}
    for n, p in fr.items():
        for az in look[n]:
            t = (p[0] + math.cos(math.radians(az)), p[1] + math.sin(math.radians(az)), p[2])
            camera(f"{n}_{az}", p, t, 36 / 2 / math.tan(math.radians(95) / 2))


def main():
    """구역 하나를 만들어 z_<구역>.blend / .json 으로 저장 (구역끼리 동시에 돌릴 수 있다)"""
    zone = k.ARGS[2]
    dict(lobby=lobby, corridor1=corridor1, stairs=stairs, corridor2=lambda: corridor2(("c31", "c32", "c33", "study")), aud=auditorium,
         classrooms=classrooms, study=study)[zone]()
    sk.save(k.OUT / f"z_{zone}.json")
    bpy.ops.wm.save_as_mainfile(filepath=str(k.OUT / f"z_{zone}.blend"))
    print("SAVED", zone, k.COUNT, "solids", len(sk.SOLID), "sec", round(k.time.time() - k.T0, 1))


if __name__ == "__main__":
    main()
