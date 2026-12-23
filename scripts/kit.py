# 공간 모델링 공용 도구 (EX-CAD 브리지). build_space.py 가 불러 쓴다.
# 좌표: 미터, Z 위. 모든 부품은 EX-CAD feature_tree 로 만든다.
import math
import sys
import time
from pathlib import Path

import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:]
REPO, OUT = Path(ARGS[0]), Path(ARGS[1])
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
    if len(shapes) > 1 and not all(q["type"] == "LINE" for q in shapes):
        # 겹치는 도형은 한 스케치에 둘 수 없으므로 도형별 ADD 피처로 나눈다 (먼저 한 번에 시도)
        try:
            if not fillet:
                run("feature_tree", name=name, recipe=recipe)
                return _dress(bpy.data.objects[name], a, loc, rot, mat)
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
    return _dress(bpy.data.objects[name], a, loc, rot, mat)


def _dress(o, a, loc, rot, mat):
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
H = 2.7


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


# ---------------------------------------------------------------- 벽·조명·카메라
def wall(a, name, p0, p1, h=H, t=0.15, col=WHITE, band=None, openings=(), base=BLACK, z=0.0):
    """p0 -> p1 (x, y) 를 중심선으로 하는 벽. openings = [(s, w, z0, z1)], s = p0 에서 개구부 중심까지 거리.
    band = (높이, 색): 벽 아래쪽 색 띠(양면). base = 걸레받이 색(None 이면 생략). 돌려준 값 = 벽 어셈블리."""
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    e = place(asm(name, a), (p0[0], p0[1], z), math.degrees(math.atan2(dy, dx)))
    cut = [R(w, z1 - z0, (s, (z0 + z1) / 2)) for s, w, z0, z1 in openings]
    tx(part(e, "wall", [R(length, h, (length / 2, h / 2))], t, loc=(0, -t / 2, 0), plane="XZ", col=col, rough=0.7,
            cuts=[thru(cut, t)] if cut else (), **PL), "paint")
    strips = ([(band[0], band[1], 0.004, 0.7)] if band else []) + ([(0.1, base, 0.008, 0.4)] if base else [])
    for bh, bcol, bt, rough in strips:
        bcut = [R(w, min(z1, bh) - z0 + 0.02, (s, (z0 + min(z1, bh)) / 2)) for s, w, z0, z1 in openings if z0 < bh]
        for y in (-t / 2 - bt, t / 2):
            o = part(e, "band", [R(length, bh, (length / 2, bh / 2))], bt, loc=(0, y, 0), plane="XZ", col=bcol,
                     rough=rough, cuts=[thru(bcut, bt)] if bcut else (), **PL)
            if bt < 0.006:
                tx(o, "paint")
    return e


LIGHTS = []


def area(name, loc, power, size=1.0):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size = power, size
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    LIGHTS.append(o)
    return o


CAMS = {}


def camera(name, loc, target, lens=18):
    from mathutils import Vector
    d = bpy.data.cameras.new(name)
    d.lens, d.clip_start = lens, 0.02
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    CAMS[name] = o
    return o
