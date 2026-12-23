# 로비(360 사진) 장면 모델링 (EX-CAD 브리지 사용)
# 실행: blender -b --factory-startup --python build_lobby.py -- <EX-CAD 저장소 경로> <출력 폴더>
import math
import sys
import time
from pathlib import Path

import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:]
REPO, OUT = Path(ARGS[0]), Path(ARGS[1])
SMOKE = False
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(REPO))
from excad_addon.ai_bridge import AiBridgeServer  # noqa: E402

bridge = AiBridgeServer.instance()
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

T0 = time.time()
COUNT = {"parts": 0, "fillet_fallback": 0}


def run(cmd, **params):
    result = bridge._dispatch_dict(dict(cmd=cmd, **params))
    if not result.get("ok"):
        raise RuntimeError(f"{cmd}: {result}")
    return result


def lin(hexcol):
    h = hexcol.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(round(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4, 5))
    return out


MATS = {}


def finish(obj, fin="PLASTIC", col="#ffffff", rough=None, metal=None, emit=None, alpha=None):
    key = (fin, col, rough, metal, emit, alpha)
    mat = MATS.get(key)
    if mat is None:
        args = dict(object=obj.name, preset=fin, color=lin(col))
        if rough is not None:
            args["roughness"] = rough
        if metal is not None:
            args["metallic"] = metal
        mat = bpy.data.materials[run("set_material", **args)["material"]]
        mat.name = f"{fin}_{col.lstrip('#')}" + ("_emit" if emit else "") + ("_glass" if alpha else "")
        shader = mat.node_tree.nodes.get("Principled BSDF")
        if emit:
            shader.inputs["Emission Color"].default_value = (*lin(col), 1)
            shader.inputs["Emission Strength"].default_value = emit
        if alpha is not None:
            shader.inputs["Alpha"].default_value = alpha
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = "BLENDED"
        MATS[key] = mat
    else:
        obj.data.materials.clear()
        obj.data.materials.append(mat)


def asm(name, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.1
    bpy.context.collection.objects.link(e)
    e.parent = parent
    return e


def place(e, loc, rz=0.0):
    e.location = loc
    e.rotation_euler = (0, 0, math.radians(rz))
    return e


NAMES = {}


def uniq(a, name):
    base = f"{a.name}.{name}"
    n = NAMES.get(base, 0)
    NAMES[base] = n + 1
    return base if n == 0 else f"{base}.{n}"


def part(a, name, shapes, depth, loc=(0, 0, 0), plane="XY", fillet=0, edges="SHARP", cuts=(), extra=(),
         extra_sketches=None, rot=None, revolve=None, **mat):
    name = uniq(a, name)
    sketches = {"p": {"plane": plane, "shapes": shapes}}
    feats = [dict({"id": "body", "type": "REVOLVE", "sketch": "p"}, **revolve) if revolve else
             {"id": "body", "type": "EXTRUDE", "sketch": "p", "depth": depth}]
    for i, cu in enumerate(cuts):
        s = {"plane": cu.get("plane", plane), "shapes": cu["shapes"]}
        if cu.get("offset"):
            s["offset"] = cu["offset"]
        sketches[f"c{i}"] = s
        feats.append({"id": f"cut{i}", "type": "EXTRUDE", "sketch": f"c{i}", "op": cu.get("op", "CUT"),
                      "depth": cu["depth"]})
    sketches.update(extra_sketches or {})
    feats.extend(extra)
    recipe = {"version": 1, "sketches": sketches, "features": feats}
    if len(shapes) > 1:
        try:  # 겹치는 도형은 한 스케치에 둘 수 없으므로 도형별 ADD 피처로 나눈다
            run("feature_tree", name=name, recipe=recipe)
            bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
        except RuntimeError as exc:
            if "touch or intersect" not in str(exc):
                raise
            sketches["p"] = {"plane": plane, "shapes": shapes[:1]}
            adds = []
            for i, s in enumerate(shapes[1:]):
                sketches[f"a{i}"] = {"plane": plane, "shapes": [s]}
                adds.append({"id": f"add{i}", "type": "EXTRUDE", "sketch": f"a{i}", "op": "ADD", "depth": depth})
            feats[1:1] = adds
    if fillet:
        try:
            run("feature_tree", name=name,
                recipe=dict(recipe, features=feats + [{"id": "round", "type": "FILLET", "edges": edges,
                                                       "radius": fillet, "segments": 3}]))
        except RuntimeError:
            COUNT["fillet_fallback"] += 1
            run("feature_tree", name=name, recipe=recipe)
    else:
        run("feature_tree", name=name, recipe=recipe)
    o = bpy.data.objects[name]
    o.location = loc
    if rot:
        o.rotation_euler = tuple(math.radians(v) for v in rot)
    o.parent = a
    finish(o, **mat)
    COUNT["parts"] += 1
    return o


def R(w, h, c=(0, 0)):
    return {"type": "RECT", "width": w, "height": h, "center": list(c)}


def C(r, c=(0, 0)):
    return {"type": "CIRCLE", "radius": r, "center": list(c)}


def box(a, name, size, c, **kw):
    """c = (중심 x, 중심 y, 바닥 z)"""
    return part(a, name, [R(size[0], size[1])], size[2], loc=c, **kw)


def plate(a, name, w, h, t, x=0, z=0, y=0, shapes=None, **kw):
    """벽(y=0)에 붙는 판. 앞면은 -Y. y = 판 뒷면의 위치."""
    return part(a, name, shapes or [R(w, h)], t, loc=(x, y - t, z), plane="XZ", **kw)


def cyl(a, name, r, length, loc, axis="Z", **kw):
    plane = {"Z": "XY", "Y": "XZ", "X": "YZ"}[axis]
    return part(a, name, [C(r)], length, loc=loc, plane=plane, **kw)


def thru(shapes, t, plane=None):
    cu = {"shapes": shapes, "offset": -0.02, "depth": t + 0.04}
    if plane:
        cu["plane"] = plane
    return cu


FONTS = {}


def font(bold=True):
    path = Path(r"C:\Windows\Fonts") / ("malgunbd.ttf" if bold else "malgun.ttf")
    if path not in FONTS:
        FONTS[path] = bpy.data.fonts.load(str(path)) if path.exists() else None
    return FONTS[path]


def text(a, s, loc, size, col="#111111", align="CENTER", rot=(90, 0, 0), bold=True, depth=0.0004, **mat):
    cu = bpy.data.curves.new(uniq(a, "text"), "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = s, size, align, "CENTER", depth
    f = font(bold)
    if f:
        cu.font = f
    o = bpy.data.objects.new(cu.name, cu)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler, o.parent = loc, tuple(math.radians(v) for v in rot), a
    finish(o, "PLASTIC", col, **mat)
    return o


# ---------------------------------------------------------------- 색상
WHITE, OFFWHITE, MINT = "#f2f2ee", "#e6e6e1", "#d9efe2"
ALU, STEEL, CHROME = "#b9bcc0", "#c8cacc", "#dfe1e3"
OAK, OAK_D = "#c79a5b", "#b98a4c"
GREEN_CHAIR = "#86b02a"
BLACK = "#141516"

METAL = dict(fin="BRUSHED_METAL")
PL = dict(fin="PLASTIC")

sys.path.insert(0, str(Path(__file__).parent))
try:
    import textures  # 절차적 질감 모듈 (없으면 단색으로 진행)
except ImportError:
    textures = None


def tx(obj, kind, axis=None, scale=1.0):
    if textures is not None and obj is not None:
        textures.tag(obj, kind, axis=axis, scale=scale)
    return obj


SKY, MINTW, TERRAZZO = "#7cc8ea", "#86dcc6", "#dcdad2"

if textures is not None:
    def _lobby_floor(g, axis, s):  # 밝은 회백색 테라조 + 잔 칩, 0.6 m 줄눈
        textures._chips(g, [(150 * s, 0.3, 0.42, "#f7f5ee"), (190 * s, 0.22, 0.4, "#6a6660"),
                            (260 * s, 0.2, 0.45, "#a58f72"), (330 * s, 0.22, 0.45, "#34322f")],
                        (0.6, 0.6, 0.003), "#8d8a83", 0.1)

    def _lobby_patch(g, axis, s):  # 짙은 회색 타일 패치
        textures._chips(g, [(140 * s, 0.28, 0.42, "#c9cbcd"), (200 * s, 0.25, 0.45, "#26282b"),
                            (300 * s, 0.2, 0.45, "#8b9197")], (0.6, 0.6, 0.004), "#2d2f32", 0.22)

    def _brick(g, axis, s):  # 외부 적벽돌
        v = g.coords()
        sep = g.nodes.new("ShaderNodeSeparateXYZ")
        g.links.new(v, sep.inputs[0])
        comb = g.nodes.new("ShaderNodeCombineXYZ")
        g.links.new(sep.outputs[0], comb.inputs[0])
        g.links.new(sep.outputs[2], comb.inputs[1])
        mortar = g.seams(comb.outputs[0], 0.21, 0.07, 0.01, 0.5)
        col = g.mix(g.ramp(g.noise(v, 9, 3), 0.3, 0.7), textures._shade(g.base, 0.75), textures._shade(g.base, 1.1))
        g.color(g.mix(mortar, col, textures._lin("#b9b2a6")))
        g.bump(g.math("SUBTRACT", 1.0, mortar), 0.4, 0.003)
        g.roughness(0.85)

    textures.BUILDERS.update(lobby_floor=_lobby_floor, lobby_patch=_lobby_patch, brick=_brick)


def quilt(obj, px=0.30, pz=0.288):
    """누빔 문짝: 버튼을 지나는 다이아몬드 골을 범프로 올린다 (문짝 로컬 x,z 기준)."""
    if textures is None or obj is None:
        return obj
    mat = obj.data.materials[0]
    if mat.get("quilt"):
        return obj
    g = textures.G(mat)
    sep = g.nodes.new("ShaderNodeSeparateXYZ")
    g.links.new(g.coords(), sep.inputs[0])
    xs, zs = g.math("DIVIDE", sep.outputs[0], px), g.math("DIVIDE", sep.outputs[2], pz)
    dist = []
    for op in ("ADD", "SUBTRACT"):
        u = g.math(op, xs, zs)
        dist.append(g.math("ABSOLUTE", g.math("SUBTRACT", g.math("FRACT", g.math("ADD", u, 0.5)), 0.5)))
    pillow = g.math("POWER", g.math("MULTIPLY", g.math("MINIMUM", dist[0], dist[1]), 2.0), 0.45)
    old = g.bsdf.inputs["Normal"].links[0].from_socket if g.bsdf.inputs["Normal"].links else None
    b = g.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = 0.8, 0.012
    g.links.new(pillow, b.inputs["Height"])
    if old is not None:
        g.links.new(old, b.inputs["Normal"])
    g.links.new(b.outputs[0], g.bsdf.inputs["Normal"])
    base = g.bsdf.inputs["Base Color"].links[0].from_socket if g.bsdf.inputs["Base Color"].links else g.base
    g.color(g.mix(g.ramp(pillow, 0.0, 0.35), (0.002, 0.002, 0.003, 1), base))
    mat["quilt"] = True
    return obj

LIME, NAVY, GOLD = "#b5c832", "#1d2a4a", "#c9a23a"
H = 2.9


# ---------------------------------------------------------------- 소품
def curtain_wall(a, L, cols, door_col=None):
    """원점 = 바닥, 길이 중심. 유리면 y 0..0.06, 앞은 -Y."""
    cw = L / cols
    rows = [(0.05, 1.05), (1.10, 2.15), (2.20, H - 0.05)]
    holes = []
    for i in range(cols):
        x = -L / 2 + cw * (i + 0.5)
        if i == door_col:
            holes.append(R(cw - 0.05, 2.25, (x, 1.025)))
            holes.append(R(cw - 0.05, rows[2][1] - rows[2][0], (x, sum(rows[2]) / 2)))
        else:
            holes += [R(cw - 0.05, z1 - z0, (x, (z0 + z1) / 2)) for z0, z1 in rows]
    part(a, "frame", [R(L, H, (0, H / 2))], 0.06, plane="XZ", cuts=[thru(holes, 0.06)], col=ALU, rough=0.3, **METAL)
    part(a, "glass", [R(L - 0.04, H - 0.04, (0, H / 2))], 0.008, loc=(0, 0.026, 0), plane="XZ", col="#8fd0ee",
         rough=0.03, alpha=0.3, **PL)
    if door_col is not None:
        x = -L / 2 + cw * (door_col + 0.5)
        lw = (cw - 0.06) / 2
        for sx in (-1, 1):
            lx = x + sx * lw / 2
            part(a, "door_leaf", [R(lw - 0.006, 2.12, (lx, 1.07)), R(lw - 0.11, 1.96, (lx, 1.09))], 0.04,
                 loc=(0, 0.01, 0), plane="XZ", col="#a9adb1", rough=0.3, **METAL)
            hx = x + sx * 0.09
            for y in (-0.04, 0.09):
                cyl(a, "door_pull", 0.014, 0.6, (hx, y, 0.8), "Z", col=CHROME, rough=0.1, **METAL)
            for z in (0.86, 1.34):
                cyl(a, "pull_post", 0.008, 0.14, (hx, -0.045, z), "Y", col=CHROME, rough=0.1, **METAL)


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
        sector("arm", 0.80, 1.48, 0.27, 0.30, LIME, fillet=0.04, a0=a0, a1=a1)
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


def padded_door(a):
    """벽(y=0) 부착, 원점 = 바닥 중심, 앞은 -Y."""
    LEATHER = "#17191d"
    part(a, "casing", [R(2.02, 2.3, (0, 1.15))], 0.05, loc=(0, -0.05, 0), plane="XZ", col="#0b0c0e", rough=0.35,
         cuts=[thru([R(1.84, 2.3, (0, 1.06))], 0.05)], **PL)
    plate(a, "back", 1.86, 2.22, 0.01, z=1.11, col="#050506", **PL)
    for sx in (-1, 1):
        lx = sx * 0.4575
        quilt(tx(plate(a, "leaf", 0.905, 2.2, 0.045, y=-0.01, x=lx, z=1.11, col=LEATHER, rough=0.55, fillet=0.006,
                       fin="FABRIC"), "leather"))
        y = -0.055
        plate(a, "molding", 0, 0, 0.009, y=y, x=lx, z=1.11, col=GOLD, rough=0.25, metal=1.0, **PL,
              shapes=[R(0.69, 1.93), R(0.655, 1.895)])
        plate(a, "molding_in", 0, 0, 0.006, y=y, x=lx, z=1.11, col=GOLD, rough=0.25, metal=1.0, **PL,
              shapes=[R(0.625, 1.865), R(0.611, 1.851)])
        plate(a, "buttons", 0, 0, 0.012, y=y + 0.004, x=lx, z=1.11, col="#c9ccd0", rough=0.2, metal=1.0, fillet=0.004,
              **PL, shapes=[C(0.016, (cx * 0.15, -0.72 + r * 0.288)) for cx in (-1, 1) for r in range(6)])
        hx = sx * 0.07
        cyl(a, "pull", 0.015, 0.75, (hx, -0.115, 0.75), "Z", col=CHROME, rough=0.08, **METAL)
        for z in (0.83, 1.42):
            cyl(a, "pull_post", 0.008, 0.06, (hx, -0.115, z), "Y", col=CHROME, rough=0.1, **METAL)
        plate(a, "hinge_edge", 0.012, 2.2, 0.047, y=-0.01, x=sx * 0.916, z=1.11, col=GOLD, rough=0.3, metal=1.0, **PL)
    plate(a, "seam", 0.008, 2.2, 0.03, y=-0.01, z=1.11, col="#030304", **PL)
    plate(a, "kick_gold", 1.81, 0.014, 0.048, y=-0.01, z=0.017, col=GOLD, rough=0.3, metal=1.0, **PL)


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


def info_desk(a):
    """원점 = 바닥 중심, 정면은 -Y. 카운터 + 작업대 + 캐노피 + 조명 레일."""
    box(a, "counter", (2.6, 0.7, 1.0), (0, 0, 0), col="#e9e6df", rough=0.5, **PL)
    box(a, "counter_kick", (2.6, 0.02, 0.1), (0, -0.355, 0), col="#2a2b2d", **PL)
    for x in (-0.87, 0, 0.87):
        plate(a, "counter_panel", 0.8, 0.78, 0.012, y=-0.35, x=x, z=0.52, col="#f3f1ea", rough=0.45, fillet=0.003,
              **PL)
    plate(a, "counter_stripe", 2.6, 0.06, 0.014, y=-0.35, z=0.95, col="#27365a", rough=0.3, **PL)
    tx(box(a, "counter_top", (2.7, 0.8, 0.04), (0, 0, 1.0), col="#27365a", rough=0.3, fillet=0.006, **PL), "vinyl")
    part(a, "sneeze_glass", [R(1.2, 0.45, (0, 0.225))], 0.008, loc=(-0.5, -0.2, 1.04), plane="XZ", col="#cfe8f2",
         rough=0.03, alpha=0.25, **PL)
    box(a, "work_top", (2.4, 0.6, 0.03), (0, 0.75, 0.72), col="#27365a", rough=0.3, **PL)
    for sx in (-1, 1):
        box(a, "work_leg", (0.04, 0.55, 0.72), (sx * 1.15, 0.75, 0), col="#8d9093", **METAL)
        box(a, "post", (0.06, 0.06, 2.3), (sx * 1.35, -0.3, 0), col="#3a3d40", **PL)
        box(a, "post", (0.06, 0.06, 2.3), (sx * 1.35, 1.3, 0), col="#3a3d40", **PL)
    box(a, "canopy", (2.82, 1.72, 0.12), (0, 0.5, 2.3), col="#d8d2c4", rough=0.6, **PL)
    box(a, "light_rail", (2.5, 0.035, 0.03), (0, -0.2, 2.27), col="#1b1c1e", **PL)
    for x in (-0.9, -0.3, 0.3, 0.9):
        cyl(a, "spot_stem", 0.008, 0.05, (x, -0.2, 2.22), "Z", col="#1b1c1e", **PL)
        cyl(a, "spot", 0.035, 0.1, (x, -0.2, 2.12), "Z", col="#1b1c1e", fillet=0.006, **PL)
        cyl(a, "spot_lens", 0.028, 0.003, (x, -0.2, 2.117), "Z", col="#fff6dd", emit=4.0, **PL)
    box(a, "monitor", (0.5, 0.03, 0.3), (0.5, 0.7, 0.82), col="#111214", rough=0.1, **PL)
    box(a, "monitor_foot", (0.2, 0.15, 0.07), (0.5, 0.72, 0.75), col="#111214", **PL)
    box(a, "keyboard", (0.38, 0.13, 0.015), (0.5, 0.5, 0.75), col="#2a2b2d", **PL)
    box(a, "brochure_rack", (0.3, 0.12, 0.25), (-0.95, -0.15, 1.04), col="#f3f1ea", **PL)
    for i, colr in enumerate(("#3b78c4", "#d8553a", "#4aa56a")):
        box(a, "brochure", (0.08, 0.01, 0.2), (-1.04 + i * 0.09, -0.215, 1.07), col=colr, **PL)
    # 사무 의자
    cyl(a, "chair_base", 0.25, 0.03, (-0.4, 1.25, 0.03), "Z", col="#1b1c1e", **PL)
    cyl(a, "chair_stem", 0.025, 0.36, (-0.4, 1.25, 0.06), "Z", col="#8d9093", **METAL)
    box(a, "chair_seat", (0.46, 0.44, 0.07), (-0.4, 1.25, 0.42), col="#22252b", fin="FABRIC", fillet=0.02)
    box(a, "chair_back", (0.42, 0.06, 0.45), (-0.4, 1.47, 0.55), col="#22252b", fin="FABRIC", fillet=0.02)


def louver_wall(a, n=4):
    """벽(y=0) 부착, 원점 = 바닥 중심."""
    w = 0.85
    for i in range(n):
        x = (i - (n - 1) / 2) * (w + 0.03)
        plate(a, "door_frame", 0, 0, 0.04, x=x, z=1.05, col="#f0f0ec", rough=0.4, **PL,
              shapes=[R(w, 2.1), R(w - 0.14, 1.96)])
        plate(a, "slats", 0, 0, 0.022, x=x, z=1.05, col="#e4e4df", rough=0.5, **PL,
              shapes=[R(w - 0.14, 0.035, (0, -0.95 + j * 0.05)) for j in range(39)])
        plate(a, "backing", w - 0.14, 1.96, 0.004, x=x, z=1.05, col="#8f9390", **PL)
        cyl(a, "knob", 0.02, 0.04, (x + (w / 2 - 0.035) * (1 if i % 2 == 0 else -1), -0.08, 1.0), "Y", col=STEEL,
            **METAL)


def slit_window(a):
    """원점 = 열림 중심. 벽 y 0..0.2, 실내는 -Y. 열림 0.3 x 0.95"""
    part(a, "frame", [R(0.4, 1.05), R(0.3, 0.95)], 0.21, loc=(0, -0.005, 0), plane="XZ", col="#f3f3ef", **PL)
    part(a, "pane", [R(0.3, 0.95)], 0.006, loc=(0, 0.1, 0), plane="XZ", col="#f4fbff", emit=3.0, **PL)
    box(a, "sash_bar", (0.3, 0.03, 0.03), (0, 0.09, -0.2), col="#f3f3ef", **PL)


# 천장 기구 (원점 = 천장면, 아래로 매달림)
def cove_light(a):
    part(a, "frame", [R(3.3, 1.9), R(2.9, 1.5)], 0.07, loc=(0, 0, -0.07), col="#f4f4f1", rough=0.6, fillet=0.02,
         **PL)
    box(a, "glow", (2.9, 1.5, 0.004), (0, 0, -0.012), col="#eef0ee", emit=0.55, **PL)


def round_light(a):
    part(a, "ring", [C(0.5), C(0.4)], 0.03, loc=(0, 0, -0.03), col="#e9e6da", rough=0.5, **PL)
    cyl(a, "lens", 0.4, 0.006, (0, 0, -0.012), "Z", col="#fffdf5", emit=1.0, **PL)


def led_bar(a):
    box(a, "body", (1.25, 0.09, 0.03), (0, 0, -0.03), col="#e4e5e3", **PL)
    box(a, "lens", (1.2, 0.06, 0.003), (0, 0, -0.033), col="#ffffff", emit=3.0, **PL)


def ac_cassette(a):
    box(a, "panel", (0.86, 0.86, 0.03), (0, 0, -0.03), col="#f0f0ed", rough=0.4, fillet=0.006, **PL)
    box(a, "grille", (0.48, 0.48, 0.003), (0, 0, -0.033), col="#cfd1cf", **PL,
        cuts=[thru([R(0.44, 0.012, (0, -0.2 + i * 0.04)) for i in range(11)], 0.003)])
    box(a, "grille_back", (0.46, 0.46, 0.001), (0, 0, -0.0305), col="#55585a", **PL)
    part(a, "vanes", [R(0.6, 0.045, (0, 0.34)), R(0.6, 0.045, (0, -0.34)), R(0.045, 0.6, (0.34, 0)),
                      R(0.045, 0.6, (-0.34, 0))], 0.002, loc=(0, 0, -0.032), col="#b9bcbb", **PL)


# ---------------------------------------------------------------- 로비 배치
LX, LY = 12.0, 12.0  # 로비 바닥 크기. 하늘색 벽 x=LX, 민트 벽 y=LY
GX, GY = 6.0, 8.0  # 유리 커튼월 모서리 (중정이 x<GX, y>GY)

shell = asm("Lobby")
props = asm("Props")
ceiling = asm("Ceiling", shell)

CY0 = -6.0  # 복도 연장부 끝 (x 9..12, y CY0..0)
tx(part(shell, "floor", [R(LX, LY)], 0.05, loc=(LX / 2, LY / 2, -0.05), col=TERRAZZO, rough=0.15, **PL,
        cuts=[{"shapes": [R(3.0, 6.2, (4.5, -9.0))], "depth": 0.05, "op": "ADD"}]), "lobby_floor")
tx(box(shell, "courtyard_paving", (GX + 2.2, LY - GY + 2.2, 0.04), (GX / 2 - 1.1, (GY + LY) / 2 + 1.1, -0.045),
       col="#a9a8a1", rough=0.8, **PL), "terrazzo_dark")
for i, (x, y) in enumerate(((6.6, 6.6), (4.8, 7.2), (3.0, 5.4), (7.8, 3.0), (2.4, 2.4))):
    tx(part(shell, "tile_patch", [R(0.594, 0.594, (sx * 0.3, sy * 0.3)) for sx in (-1, 1) for sy in (-1, 1)], 0.003,
            loc=(x, y, 0), rot=(0, 0, 0), col="#6f747a", rough=0.4, **PL), "lobby_patch")
part(shell, "tactile_strip", [R(0.29, 0.29, (i * 0.3, 0)) for i in range(-5, 6)], 0.005, loc=(3.0, GY - 0.45, 0),
     col="#e3b62a", rough=0.5, **PL)
part(shell, "tactile_dots", [C(0.012, (i * 0.3 + dx * 0.07, dy * 0.07)) for i in range(-5, 6) for dx in (-1, 0, 1)
                             for dy in (-1, 0, 1)], 0.004, loc=(3.0, GY - 0.45, 0.005), col="#e3b62a", rough=0.5,
     **PL)
# 벽
tx(box(shell, "wall_sky", (0.2, LY - CY0 + 0.4, H), (LX + 0.1, (LY + CY0) / 2, 0), col=SKY, rough=0.7, **PL), "paint")
box(shell, "wall_sky_base", (0.008, LY - CY0, 0.1), (LX - 0.004, (LY + CY0) / 2, 0), col=BLACK, **PL)
slit_x = (9.2, 10.3)
tx(part(shell, "wall_mint", [R(LX - GX, H, ((LX + GX) / 2, H / 2))], 0.2, loc=(0, LY, 0), plane="XZ",
        cuts=[thru([R(0.3, 0.95, (x, 1.95)) for x in slit_x], 0.2)], col=MINTW, rough=0.7, **PL), "paint")
part(shell, "wall_mint_base", [R(LX - GX, 0.1, ((LX + GX) / 2, 0.05))], 0.008, loc=(0, LY - 0.008, 0), plane="XZ",
     col=BLACK, **PL)
tx(box(shell, "courtyard_wall", (GX + 2.4, 0.2, 3.4), (GX / 2 - 1.2, LY + 2.2, 0), col="#a5583f", rough=0.85, **PL),
   "brick")
tx(box(shell, "courtyard_wall_west", (0.2, LY - GY + 2.3, 3.4), (-2.3, (GY + LY) / 2 + 1.15, 0), col="#d9d5c8",
       rough=0.85, **PL), "paint")
ext = place(asm("Courtyard", props), (GX / 2 - 1.2, LY + 2.1, 0))
for i in range(3):
    for z in (1.6,):
        plate(ext, "window_frame", 0, 0, 0.05, x=-2.4 + i * 2.4, z=z, col="#e8e6df", **PL,
              shapes=[R(1.6, 1.4), R(1.46, 1.26)])
        plate(ext, "window_glass", 1.46, 1.26, 0.01, x=-2.4 + i * 2.4, z=z, col="#31465c", rough=0.05, **PL)
for i in range(9):
    cyl(ext, "rail_post", 0.02, 1.1, (-3.6 + i * 0.9, -1.2, 0), "Z", col="#55585b", **METAL)
for z in (0.55, 1.08):
    cyl(ext, "rail_bar", 0.018, 7.4, (-3.7, -1.2, z), "X", col="#55585b", **METAL)
box(ext, "bench", (1.6, 0.4, 0.42), (1.5, -2.6, 0), col="#8b6a48", fin="WOOD", fillet=0.01)
# 열린 쪽을 막는 벽과 복도 연장부
PALE = "#dfeeee"
tx(box(shell, "wall_left", (0.2, GY + 0.2, H), (-0.1, GY / 2 - 0.1, 0), col=PALE, rough=0.7, **PL), "paint")
tx(box(shell, "wall_south", (9.2, 0.2, H), (4.4, -0.1, 0), col=PALE, rough=0.7, **PL), "paint")
box(shell, "wall_south_base", (9.0, 0.008, 0.1), (4.5, 0.004, 0), col=BLACK, **PL)
tx(box(shell, "wall_corridor", (0.2, -CY0, H), (8.9, CY0 / 2, 0), col=SKY, rough=0.7, **PL), "paint")
box(shell, "wall_corridor_base", (0.008, -CY0, 0.1), (9.004, CY0 / 2, 0), col=BLACK, **PL)
tx(part(shell, "wall_corridor_end", [R(3.4, H, (10.5, H / 2))], 0.2, loc=(0, CY0 - 0.2, 0), plane="XZ", col=PALE,
        rough=0.7, cuts=[thru([R(0.3, 0.95, (10.5, 1.95))], 0.2)], **PL), "paint")
tx(part(ceiling, "ceiling_slab", [R(LX + 0.2, LY + 0.2)], 0.04, loc=(LX / 2, LY / 2, H), col="#f1f0ec", rough=0.9,
        cuts=[thru([R(6.4, 4.4, (-3.2, 4.2))], 0.04),
              {"shapes": [R(3.0, 6.2, (4.5, -9.0))], "depth": 0.04, "op": "ADD"}], **PL), "ceiling_tile")

for x in slit_x:
    a = place(asm("SlitWindow", props), (x, LY, 1.95)); slit_window(a)
a = place(asm("SlitWindow_Corridor", props), (10.5, CY0, 1.95), 180); slit_window(a)
a = place(asm("PaddedDoor_Corridor", props), (LX, -2.8, 0), -90); padded_door(a)
a = place(asm("LEDBar_Corridor", ceiling), (10.5, -3.0, H), 90); led_bar(a)

# 유리 커튼월 (L자)
a = place(asm("CurtainWall_Front", props), (GX / 2, GY, 0)); curtain_wall(a, GX, 4, door_col=1)
a = place(asm("CurtainWall_Side", props), (GX, (GY + LY) / 2, 0), 90); curtain_wall(a, LY - GY, 3)
a = place(asm("CurtainWall_CornerPost", props), (GX, GY, 0))
box(a, "post", (0.09, 0.09, H), (0.015, 0.015, 0), col=ALU, rough=0.3, **METAL)

a = place(asm("Column", props), (4.4, 5.6, 0)); column(a)
a = place(asm("Planter", props), (6.85, 8.75, 0)); planter(a)

# 라운지
LC = (9.0, 10.15)
a = place(asm("Sofa_Back", props), (*LC, 0), 0); sofa(a, 42)
a = place(asm("Sofa_Left", props), (*LC, 0), 105); sofa(a, 30)
a = place(asm("Sofa_Right", props), (*LC, 0), -105); sofa(a, 30)
a = place(asm("RoundTable", props), (*LC, 0)); round_table(a)

# 하늘색 벽 (x=LX, -X를 향함 -> -90도)
a = place(asm("PaddedDoor_Near", props), (LX, 5.6, 0), -90); padded_door(a)
a = place(asm("PaddedDoor_Far", props), (LX, 8.4, 0), -90); padded_door(a)
a = place(asm("Plaque", props), (LX, 3.7, 2.3), -90); plaque(a)
a = place(asm("WallPlate", props), (LX, 4.25, 0.5), -90); wall_plate(a)
a = place(asm("TVStand", props), (LX - 0.55, 2.4, 0), -90); tv_stand(a)

# 안내 데스크 (왼쪽)
a = place(asm("InfoDesk", props), (1.9, 2.3, 0), 90); info_desk(a)
a = place(asm("LouverWall", props), (0, 2.5, 0), 90); louver_wall(a)

# 천장 기구
a = place(asm("CoveLight", ceiling), (7.2, 5.2, H)); cove_light(a)
a = place(asm("RoundLight", ceiling), (9.8, 2.6, H)); round_light(a)
for i, y in enumerate((9.2, 10.6)):
    a = place(asm(f"LEDBar_{i + 1}", ceiling), (9.0, y, H)); led_bar(a)
a = place(asm("LEDBar_3", ceiling), (3.0, 6.9, H)); led_bar(a)
a = place(asm("ACCassette", ceiling), (2.8, 3.6, H)); ac_cassette(a)

print("BUILD", COUNT, "seconds", round(time.time() - T0, 1))

# ---------------------------------------------------------------- 조명·카메라·저장
if textures is not None:
    textures.auto()
for m in bpy.data.materials:
    if m.name.endswith("_glass") and hasattr(m, "use_transparent_shadow"):
        m.use_transparent_shadow = True
scene = bpy.context.scene
world = bpy.data.worlds.new("World") if not scene.world else scene.world
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.8, 0.88, 0.95, 1)
bg.inputs[1].default_value = 0.35


def area(name, loc, power, size):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size = power, size
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    return o


for i, (x, y, p, s) in enumerate(((7.2, 5.2, 90, 1.5), (9.8, 2.6, 50, 0.8), (9.0, 9.9, 55, 1.0),
                                  (3.0, 6.5, 50, 1.0), (2.8, 2.5, 60, 1.0), (10.5, 6.5, 40, 1.0),
                                  (10.5, -3.0, 50, 1.0), (5.5, 1.5, 40, 1.0))):
    area(f"Light_{i + 1}", (x, y, H - 0.12), p, s)
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy, sun.data.angle = 5.0, math.radians(1.5)
sun.data.color = (1.0, 0.93, 0.82)
bpy.context.collection.objects.link(sun)
sun.rotation_euler = (math.radians(-50), 0, math.radians(38))  # 중정 쪽에서 낮게 들어와 창살 그림자를 만든다

CAMS = {}


def camera(name, loc, target, lens=24):
    from mathutils import Vector
    d = bpy.data.cameras.new(name)
    d.lens, d.clip_start = lens, 0.02
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    CAMS[name] = o


EYE = (7.6, 4.6, 1.55)
camera("Cam_Overview", (-4.5, -8.0, 12.0), (6.2, 6.2, 0.5), 30)
camera("Cam_Lounge", EYE, (8.2, 10.5, 1.2), 16)
camera("Cam_Doors", (7.4, 3.6, 1.55), (12.0, 6.4, 1.2), 16)
camera("Cam_Column_Glass", (8.2, 3.2, 1.55), (3.6, 8.0, 1.3), 16)
camera("Cam_Desk", (6.6, 3.4, 1.55), (1.2, 2.4, 1.1), 18)
camera("Cam_Lounge_Close", (7.6, 7.6, 1.4), (9.6, 10.4, 0.6), 20)
scene.camera = CAMS["Cam_Lounge"]
scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
scene.view_settings.view_transform = "Standard"
# 실내만 남긴다: 유리 너머 외부(중정)는 지운다
for o in [o for o in scene.objects if "courtyard" in o.name.lower()
          or any("courtyard" in p.name.lower() for p in [o.parent, getattr(o.parent, "parent", None)] if p)]:
    bpy.data.objects.remove(o, do_unlink=True)
blend = OUT / "lobby.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
print("SAVED", blend)

engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
hidden = [o for o in ceiling.children_recursive]
for name, cam in CAMS.items():
    for o in hidden:
        o.hide_render = name == "Cam_Overview"
    scene.camera = cam
    scene.render.filepath = str(OUT / f"render_{name}.png")
    try:
        bpy.ops.render.render(write_still=True)
        print("RENDER", name)
    except Exception as exc:
        print("RENDER FAILED", name, exc)
for o in hidden:
    o.hide_render = False
# 사진 촬영 위치에서 30도 간격으로 돌려 본 12장 (뷰어용)
spin_dir = OUT / "spin"
spin_dir.mkdir(exist_ok=True)
spin = bpy.data.objects.new("Cam_Spin", bpy.data.cameras.new("Cam_Spin"))
bpy.context.collection.objects.link(spin)
spin.data.lens, spin.data.clip_start = 16, 0.02
spin.location = EYE
scene.camera = spin
scene.render.resolution_x, scene.render.resolution_y = 960, 720
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 88
for i in range(12):
    spin.rotation_euler = (math.radians(88), 0, math.radians(-30 * i))
    scene.render.filepath = str(spin_dir / f"f{i:02d}.jpg")
    bpy.ops.render.render(write_still=True)
print("SPIN ok")
scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
scene.render.image_settings.file_format = "PNG"
scene.camera = CAMS["Cam_Lounge"]
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
try:
    bpy.ops.export_scene.gltf(filepath=str(OUT / "lobby.glb"), export_apply=True)
    print("GLB ok")
except Exception as exc:
    print("GLB FAILED", exc)
print("DONE", COUNT, "seconds", round(time.time() - T0, 1))
