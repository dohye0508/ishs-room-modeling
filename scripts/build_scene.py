# 과제연구C 실 + 복도 소품 모델링 (EX-CAD 브리지 사용)
# 실행: blender -b --factory-startup --python build_scene.py -- <EX-CAD 저장소 경로> <출력 폴더> [smoke]
import math
import sys
import time
from pathlib import Path

import bpy

ARGS = sys.argv[sys.argv.index("--") + 1:]
REPO, OUT = Path(ARGS[0]), Path(ARGS[1])
MODE = ARGS[2] if len(ARGS) > 2 else "room"
SMOKE = MODE == "smoke"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(REPO))
from excad_addon.ai_bridge import AiBridgeServer  # noqa: E402
sys.path.insert(0, str(Path(__file__).parent))
import textures  # noqa: E402
import phototex  # noqa: E402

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


def poly(pts, r=0.0, n=6):
    """닫힌 다각형(모서리 둥글림 r: 숫자 또는 꼭짓점별 목록)을 LINE 도형 목록으로."""
    rs = r if isinstance(r, (list, tuple)) else [r] * len(pts)
    out = []
    for i, b in enumerate(pts):
        pa, pc = pts[i - 1], pts[(i + 1) % len(pts)]
        if rs[i] <= 0:
            out.append(tuple(b))
            continue
        va, vc = (pa[0] - b[0], pa[1] - b[1]), (pc[0] - b[0], pc[1] - b[1])
        la, lc = math.hypot(*va), math.hypot(*vc)
        d = min(rs[i], 0.45 * la, 0.45 * lc)
        p1 = (b[0] + va[0] / la * d, b[1] + va[1] / la * d)
        p2 = (b[0] + vc[0] / lc * d, b[1] + vc[1] / lc * d)
        for k in range(n + 1):
            t = k / n
            out.append(((1 - t) ** 2 * p1[0] + 2 * t * (1 - t) * b[0] + t * t * p2[0],
                        (1 - t) ** 2 * p1[1] + 2 * t * (1 - t) * b[1] + t * t * p2[1]))
    return [{"type": "LINE", "start": list(out[i]), "end": list(out[(i + 1) % len(out)])} for i in range(len(out))]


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


# ---------------------------------------------------------------- 스위치·컨트롤러
def vent_controller(a):
    plate(a, "body", 0.095, 0.13, 0.014, fillet=0.004, col=WHITE, **PL)
    face = plate(a, "face", 0.09, 0.125, 0.0005, y=-0.014, col=WHITE, **PL)
    if not phototex.apply(face, "vent_controller", 0.3):
        vent_controller_drawn(a)
    plate(a, "screen_glass", 0.056, 0.043, 0.0006, y=-0.0145, z=0.0255, x=-0.0005, col="#4c504d", rough=0.08,
          alpha=0.55, **PL)


def evac_map(a):
    plate(a, "board", 0.42, 0.30, 0.006, col="#565d58", fillet=0.001, **PL)
    face = plate(a, "face", 0.418, 0.298, 0.0006, y=-0.006, col="#f4f6f5", **PL)
    if not phototex.apply(face, "evac_map", 0.25):
        evac_map_drawn(a)


def switch_single(a):
    plate(a, "plate", 0.07, 0.115, 0.008, fillet=0.002, col=WHITE, **PL)
    plate(a, "rocker", 0.036, 0.07, 0.004, y=-0.008, fillet=0.001, col="#fbfbf8", **PL)


def switch_wide(a):
    plate(a, "plate", 0.085, 0.125, 0.008, fillet=0.002, col=WHITE, **PL)
    plate(a, "rocker", 0.05, 0.085, 0.004, y=-0.008, fillet=0.001, col="#fbfbf8", **PL)
    text(a, "일괄소등", (0, -0.0125, 0), 0.007, "#8a8a86")


def switch_quad(a):
    plate(a, "plate", 0.13, 0.125, 0.008, fillet=0.002, col=WHITE, **PL)
    plate(a, "rockers", 0, 0, 0.004, y=-0.008, col="#fbfbf8", fillet=0.0008, **PL,
          shapes=[R(0.049, 0.044, (sx * 0.0255, sz * 0.023)) for sx in (-1, 1) for sz in (-1, 1)])


def vent_controller_drawn(a):
    plate(a, "body", 0.095, 0.13, 0.014, fillet=0.004, col=WHITE, **PL)
    plate(a, "screen", 0.058, 0.048, 0.001, y=-0.014, z=0.03, col="#565a57", rough=0.2, **PL)
    labels = {(-1, 0): "자동", (0, 0): "모드", (1, 0): "UP", (-1, 1): "필터", (0, 1): "예약", (1, 1): "Down",
              (-1, 2): "풍량", (1, 2): "운전/정지"}
    plate(a, "buttons", 0, 0, 0.0012, y=-0.014, col="#fafaf7", fillet=0.0004, **PL,
          shapes=[R(0.017, 0.017, (cx * 0.027, -0.012 - row * 0.02)) for (cx, row) in labels])
    for (cx, row), label in labels.items():
        z = -0.012 - row * 0.02
        text(a, label, (cx * 0.027, -0.0155, z - 0.005), 0.0034, "#222222")
        plate(a, "icon", 0, 0, 0.0004, y=-0.0152, x=cx * 0.027, z=z + 0.0025, col="#2b2b2b", **PL,
              shapes=[C(0.0042), C(0.003)])


def ac_controller(a, now="16.0°"):
    plate(a, "body", 0.125, 0.118, 0.016, fillet=0.006, col="#e7e7e4", rough=0.4, **PL)
    plate(a, "bezel", 0.105, 0.063, 0.0006, y=-0.016, x=-0.002, z=0.014, col="#c9c9cd", **PL)
    plate(a, "screen", 0.101, 0.059, 0.001, y=-0.016, x=-0.002, z=0.014, col="#f7f0f7", emit=1.15, rough=0.12, **PL)
    plate(a, "slit", 0.034, 0.0045, 0.0006, y=-0.016, x=0.01, z=0.0505, col="#38383a", **PL)
    y = -0.0173
    text(a, "실내기", (-0.047, y, 0.0365), 0.0046, "#3a3a3a", align="LEFT", bold=False)
    text(a, "설정온도", (-0.026, y, 0.027), 0.0031, "#c3c6dd", bold=False)
    text(a, "25°", (-0.027, y, 0.012), 0.02, "#c2c6e0", bold=False)
    text(a, "현재온도", (0.018, y, 0.0225), 0.0031, "#444444", bold=False)
    text(a, now, (0.022, y, 0.011), 0.0115, "#1d1d1d")
    K = "#a3a6aa"
    plate(a, "keys", 0, 0, 0.0004, y=-0.016, col=K, **PL,
          shapes=[R(0.006, 0.0011, (-0.0076, -0.031)), R(0.006, 0.0011, (-0.009, -0.053)),
                  R(0.006, 0.0011, (0.029, -0.0298)), R(0.006, 0.0011, (0.029, -0.0322)),
                  R(0.0011, 0.005, (-0.02, -0.041)), R(0.0011, 0.005, (0.0034, -0.041)),
                  R(0.0075, 0.0042, (-0.009, -0.041))])
    plate(a, "key_rings", 0, 0, 0.0004, y=-0.016, col=K, **PL,
          shapes=[C(0.0042, (-0.047, -0.0436)), C(0.0032, (-0.047, -0.0436))])
    plate(a, "key_fan", 0, 0, 0.0004, y=-0.016, col=K, **PL,
          shapes=[C(0.004, (0.025, -0.046)), C(0.0015, (0.025, -0.046))])


def evac_map_drawn(a):
    W, H = 0.42, 0.30
    plate(a, "board", W, H, 0.006, col="#565d58", fillet=0.001, **PL)
    y = -0.006
    plate(a, "panel", 0.395, 0.235, 0.0006, y=y, z=-0.02, col="#f4f6f5", fillet=0.0002, **PL)
    plate(a, "tab", 0.17, 0.03, 0.0006, y=y, x=0.105, z=0.112, col="#f4f6f5", **PL)
    y2 = y - 0.0006
    text(a, "비상대피안내도(3층)", (-0.095, y - 0.0003, 0.123), 0.021, "#f5f5f5")
    text(a, "EMERGENCY EVACUATION MAP", (0.105, y2 - 0.0002, 0.112), 0.0085, "#1a1a1a")
    # 평면도: 복도(노랑) + 실 구획
    def blk(name, w, h, x, z, col):
        plate(a, name, w, h, 0.0005, y=y2, x=x, z=z, col=col, **PL)

    blk("corridor", 0.31, 0.02, -0.02, 0.012, "#e6e86a")
    north = [(-0.105, 0.05, "#aeb3b1"), (-0.063, 0.026, "#fbfbfb"), (-0.037, 0.026, "#fbfbfb"),
             (-0.011, 0.026, "#fbfbfb"), (0.015, 0.026, "#fbfbfb"), (0.051, 0.046, "#fbfbfb"),
             (0.098, 0.048, "#fbfbfb")]
    for x, w, col in north:
        blk("room_n", w - 0.0015, 0.036, x, 0.042, col)
    south = [(-0.105, 0.024, "#f0c9d3"), (-0.08, 0.024, "#f0c9d3"), (-0.03, 0.074, "#7a1f6b"),
             (0.021, 0.024, "#fbfbfb"), (0.058, 0.048, "#fbfbfb"), (0.094, 0.022, "#fbfbfb"),
             (0.118, 0.024, "#fbfbfb")]
    for x, w, col in south:
        blk("room_s", w - 0.0015, 0.032, x, -0.016, col)
    blk("stairs", 0.045, 0.036, -0.155, 0.042, "#dfe3e1")
    plate(a, "walls", 0, 0, 0.0007, y=y2, col="#111111", **PL,
          shapes=[R(0.31, 0.0012, (-0.02, 0.0605)), R(0.31, 0.0012, (-0.02, 0.0225)),
                  R(0.31, 0.0012, (-0.02, 0.0015)), R(0.24, 0.0012, (0.005, -0.0325))])
    for x, z in ((-0.19, 0.012), (-0.155, 0.04), (0.152, -0.012)):
        blk("exit", 0.02, 0.02, x, z, "#2f9e44")
        text(a, "EXIT", (x, y2 - 0.0006, z - 0.006), 0.0045, "#f5f5f5")
    plate(a, "route", 0, 0, 0.0008, y=y2, col="#c0281f", **PL,
          shapes=[R(0.3, 0.0016, (-0.025, 0.012)), R(0.0016, 0.012, (-0.125, 0.018)),
                  R(0.0016, 0.016, (0.135, 0.004))])
    plate(a, "here", 0, 0, 0.0012, y=y2, x=-0.055, z=-0.004, col="#ffffff", shapes=[C(0.0035)], **PL)
    text(a, "현위치", (-0.055, y2 - 0.0006, -0.011), 0.0045, "#f5f5f5")
    blk("box1", 0.075, 0.008, -0.085, -0.062, "#3a3a3a")
    blk("box2", 0.075, 0.008, 0.07, -0.062, "#3a3a3a")
    text(a, "화재시 대피방법", (-0.085, y2 - 0.0006, -0.062), 0.0055, "#f5f5f5")
    text(a, "비상 연락망", (0.07, y2 - 0.0006, -0.062), 0.0055, "#f5f5f5")
    blk("info1", 0.11, 0.035, -0.085, -0.088, "#d6e9f5")
    blk("info2", 0.11, 0.035, 0.07, -0.088, "#d6e9f5")
    text(a, "소방대  119", (0.07, y2 - 0.0006, -0.078), 0.005, "#222222")
    text(a, "※ 평상시 작은 관심이 여러분의 소중한 생명을 지킬 수 있습니다 ※", (0, y2 - 0.0002, -0.117),
         0.0058, "#c0281f")
    text(a, "인천과학고등학교", (0, y - 0.0003, -0.139), 0.0095, "#f5f5f5")


def ext_box(a):
    S = dict(fin="BRUSHED_METAL", rough=0.32)
    plate(a, "frame", 0, 0, 0.016, col="#aeb2b6", fillet=0.003, shapes=[R(0.30, 0.62), R(0.252, 0.572)], **S)
    plate(a, "gap", 0.252, 0.572, 0.004, col="#1d1e20", **PL)
    plate(a, "door", 0.244, 0.564, 0.006, y=-0.004, col="#c2c5c8", fillet=0.0015, **S)
    y = -0.010
    plate(a, "pull_cup", 0, 0, 0.0015, y=y, x=-0.052, z=-0.035, col="#e6e8ea", rough=0.08, **METAL,
          shapes=[{"type": "SLOT", "length": 0.105, "width": 0.036, "center": [0, 0], "angle_deg": 90}])
    plate(a, "pull_slot", 0, 0, 0.002, y=y, x=-0.044, z=-0.035, col="#0e0f10", **PL,
          shapes=[{"type": "SLOT", "length": 0.082, "width": 0.007, "center": [0, 0], "angle_deg": 90}])
    plate(a, "pull_lock", 0, 0, 0.0025, y=y, x=-0.056, z=-0.072, col="#8f9396", shapes=[C(0.005)], **METAL)
    for ch, z in (("소", 0.16), ("화", 0.0), ("기", -0.16)):
        text(a, ch, (0.045, y - 0.0005, z), 0.075, "#b08a3a", depth=0.002, rough=0.3, metal=0.9)


def dept_board(a):
    """앞면은 원본 사진을 펴서 입힌다. 이름 칸은 phototex.MASKS 로 가린다."""
    G, W, H = "#4fb53a", 0.95, 0.62
    FR = (-W / 2, -H / 2, W, H)

    def px(x0, y0, x1, y1):  # 펴진 사진(1500x980) 픽셀 -> (폭, 높이, 중심x, 중심z)
        return ((x1 - x0) / 1500 * W, (y1 - y0) / 980 * H, ((x0 + x1) / 3000 - 0.5) * W, (0.5 - (y0 + y1) / 1960) * H)

    iw, ih, ix, iz = px(95, 200, 1392, 885)
    parts = [plate(a, "frame", 0, 0, 0.042, col=G, fillet=0.003, **PL, shapes=[R(W, H), R(iw, ih, (ix, iz))]),
             plate(a, "panel", iw, ih, 0.028, x=ix, z=iz, col="#d5ecf5", **PL)]
    for x0, y0, x1, y1 in ((590, 262, 962, 490), (350, 568, 725, 797), (905, 563, 1287, 797)):
        cw, ch, cx, cz = px(x0, y0, x1, y1)
        parts.append(plate(a, "card", cw, ch, 0.003, y=-0.028, x=cx, z=cz, col="#f4f6f8", **PL))
    for o in parts:
        phototex.apply(o, "dept_board", 0.35, frame=FR)


# ---------------------------------------------------------------- 문·창
def knob(a, x, z, y_front):
    cyl(a, "rose", 0.031, 0.006, (x, y_front - 0.006, z), "Y", col=STEEL, rough=0.2, **METAL)
    cyl(a, "neck", 0.012, 0.03, (x, y_front - 0.036, z), "Y", col=STEEL, rough=0.2, **METAL)
    cyl(a, "knob", 0.027, 0.03, (x, y_front - 0.066, z), "Y", col=STEEL, rough=0.15, fillet=0.006, **METAL)
    cyl(a, "lock", 0.006, 0.002, (x, y_front - 0.068, z), "Y", col="#77797b", **METAL)


def door_frame(a, w, h, f, col, fin, transom=0.0):
    """문 열림 중심 바닥이 원점. 벽은 y 0..0.15."""
    top = h + f + (transom + f if transom else 0)
    cuts = [thru([R(w, h + 0.1, (0, h / 2 - 0.05))], 0.2)]
    if transom:
        cuts.append(thru([R(w, transom, (0, h + f + transom / 2))], 0.2))
    part(a, "frame", [R(w + 2 * f, top, (0, top / 2))], 0.17, loc=(0, -0.01, 0), plane="XZ", cuts=cuts,
         col=col, fin=fin, rough=0.45)
    return w + 2 * f - 0.02, top - 0.01


def eps_door(a):
    cut = door_frame(a, 0.9, 2.05, 0.05, "#c5c4b8", "PLASTIC")
    plate(a, "leaf", 0.894, 2.044, 0.04, y=0.07, z=1.022, col="#cfcec3", rough=0.5, **PL)
    knob(a, 0.37, 1.0, 0.03)
    plate(a, "sign", 0.21, 0.1, 0.001, y=0.03, z=1.72, col="#fbfbfb", **PL)
    text(a, "EPS실", (0, 0.0285, 1.72), 0.062, "#111111")
    for z in (0.25, 1.02, 1.8):
        cyl(a, "hinge", 0.008, 0.1, (-0.452, 0.026, z - 0.05), "Z", col=STEEL, **METAL)
    return cut


def lever(a, x, z, y, sign):
    """sign=-1: -Y 쪽 손잡이, +1: +Y 쪽"""
    y0 = y - 0.008 if sign < 0 else y
    cyl(a, "rose", 0.026, 0.008, (x, y0, z), "Y", col=STEEL, rough=0.2, **METAL)
    y1 = y - 0.05 if sign < 0 else y + 0.008
    cyl(a, "neck", 0.009, 0.042, (x, y1, z), "Y", col=STEEL, rough=0.2, **METAL)
    yc = y - 0.05 if sign < 0 else y + 0.05
    box(a, "bar", (0.125, 0.016, 0.018), (x + 0.052, yc, z - 0.009), col=STEEL, rough=0.2, fillet=0.004, **METAL)


def wood_door(a, swing=-28):
    cut = door_frame(a, 0.9, 2.05, 0.05, OAK, "WOOD", transom=0.33)
    plate(a, "transom_glass", 0.9, 0.33, 0.006, y=0.08, z=2.05 + 0.05 + 0.165, col="#2a3236", alpha=0.55,
          rough=0.05, **PL)
    leaf = asm("Leaf", a)
    leaf.location, leaf.rotation_euler = (0.447, 0.15, 0), (0, 0, math.radians(swing))
    slit = R(0.34, 0.085, (-0.447, 1.37))
    part(leaf, "slab", [R(0.894, 2.04, (-0.447, 1.022))], 0.04, loc=(0, -0.04, 0), plane="XZ",
         cuts=[thru([slit], 0.04)], col=OAK, fin="WOOD", rough=0.45)
    for zc, h in ((0.27, 0.34), (0.65, 0.30), (1.01, 0.30), (1.37, 0.30), (1.76, 0.36)):
        for y in (-0.04, 0.006):
            cuts = [thru([slit], 0.006)] if zc == 1.37 else ()
            part(leaf, "panel", [R(0.73, h, (-0.447, zc))], 0.006, loc=(0, y - 0.006, 0), plane="XZ", cuts=cuts,
                 col=OAK_D, fin="WOOD", rough=0.5, fillet=0.002)
    part(leaf, "slit_trim", [R(0.37, 0.115, (-0.447, 1.37)), R(0.33, 0.075, (-0.447, 1.37))], 0.056,
         loc=(0, -0.048, 0), plane="XZ", col=OAK, fin="WOOD", rough=0.45)
    part(leaf, "slit_glass", [slit], 0.006, loc=(0, -0.023, 0), plane="XZ", col="#2a3236", alpha=0.5, rough=0.05,
         **PL)
    lever(leaf, -0.83, 1.0, -0.04, -1)
    lever(leaf, -0.83, 1.0, 0.0, 1)
    for z in (0.25, 1.02, 1.8):
        cyl(leaf, "hinge", 0.008, 0.1, (0.002, 0.004, z - 0.05), "Z", col=STEEL, **METAL)
    return cut


def interior_window(a):
    """원점 = 열림 중심. 벽 y 0..0.15. 열림 1.6 x 1.3"""
    part(a, "casing", [R(1.72, 1.42), R(1.5, 1.2)], 0.174, loc=(0, -0.012, 0), plane="XZ", col=OAK, fin="WOOD",
         rough=0.45, fillet=0.003)
    box(a, "rail", (1.5, 0.1, 0.08), (0, 0.075, -0.04), col=OAK, fin="WOOD", rough=0.45)
    for zc in (-0.32, 0.32):
        for sx, y in ((-1, 0.03), (1, 0.075)):
            part(a, "sash", [R(0.775, 0.56), R(0.655, 0.44)], 0.035, loc=(sx * 0.3625, y, zc), plane="XZ",
                 col=OAK_D, fin="WOOD", rough=0.45, fillet=0.002)
            part(a, "glass", [R(0.66, 0.445)], 0.006, loc=(sx * 0.3625, y + 0.0145, zc), plane="XZ", col="#a9d4ea",
                 rough=0.3, alpha=0.9, **PL)
    return 1.6, 1.3


def exterior_window(a):
    """원점 = 열림 중심. 벽 y 0..0.15 (실내가 -Y). 열림 1.6 x 1.2 + 롤 블라인드"""
    part(a, "casing", [R(1.66, 1.26), R(1.5, 1.1)], 0.16, loc=(0, -0.005, 0), plane="XZ", col=ALU, rough=0.35,
         **METAL)
    box(a, "mullion", (0.05, 0.06, 1.1), (0, 0.075, -0.55), col=ALU, rough=0.35, **METAL)
    part(a, "glass", [R(1.5, 1.1)], 0.006, loc=(0, 0.075, 0), plane="XZ", col="#cfe3ea", rough=0.05, alpha=0.35,
         **PL)
    cyl(a, "blind_tube", 0.022, 1.7, (-0.85, -0.06, 0.70), "X", col="#e9e9e6", **PL)
    for sx in (-1, 1):
        box(a, "blind_bracket", (0.012, 0.06, 0.05), (sx * 0.856, -0.03, 0.675), col="#e9e9e6", **PL)
    part(a, "blind_fabric", [R(1.64, 1.25, (0, 0.075))], 0.0015, loc=(0, -0.04, 0), plane="XZ", col="#c5cacd",
         fin="FABRIC", rough=0.9)
    cyl(a, "blind_bar", 0.011, 1.66, (-0.83, -0.04, -0.55), "X", col="#f4f4f2", **PL)
    cyl(a, "blind_chain", 0.002, 1.05, (0.835, -0.062, -0.35), "Z", col="#e9e9e6", **PL)


# ---------------------------------------------------------------- 가구·기기
def chair(a):
    box(a, "seat", (0.45, 0.43, 0.035), (0, -0.01, 0.43), col=GREEN_CHAIR, rough=0.45, fillet=0.012, **PL)
    holes = [C(0.006, (x * 0.05, z)) for x in range(-3, 4) for z in (-0.045, -0.085)]
    slot = {"type": "SLOT", "length": 0.12, "width": 0.028, "center": [0, 0.125]}
    part(a, "back", [R(0.43, 0.36)], 0.024, loc=(0, 0.215, 0.74), plane="XZ", rot=(-9, 0, 0),
         cuts=[thru([slot] + holes, 0.024)], col=GREEN_CHAIR, rough=0.45, fillet=0.008, **PL)
    for sx in (-1, 1):
        cyl(a, "leg_f", 0.011, 0.44, (sx * 0.2, -0.2, 0), "Z", col="#9a9da1", rough=0.3, **METAL)
        cyl(a, "leg_b", 0.011, 0.66, (sx * 0.2, 0.2, 0), "Z", col="#9a9da1", rough=0.3, **METAL)
        cyl(a, "foot", 0.013, 0.012, (sx * 0.2, -0.2, 0), "Z", col="#2a2a2a", fin="RUBBER")
        cyl(a, "foot", 0.013, 0.012, (sx * 0.2, 0.2, 0), "Z", col="#2a2a2a", fin="RUBBER")
    box(a, "rail", (0.4, 0.02, 0.02), (0, 0.2, 0.40), col="#9a9da1", rough=0.3, **METAL)
    box(a, "rail", (0.4, 0.02, 0.02), (0, -0.2, 0.40), col="#9a9da1", rough=0.3, **METAL)


def lab_table(a):
    textures.tag(box(a, "top", (1.5, 0.75, 0.04), (0, 0, 0.71), col="#ecece8", rough=0.3, fillet=0.004, **PL),
                 "stone_white")
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(a, "leg", (0.04, 0.04, 0.71), (sx * 0.71, sy * 0.335, 0), col=WHITE, rough=0.4, **PL)
            cyl(a, "foot", 0.012, 0.012, (sx * 0.71, sy * 0.335, -0.0), "Z", col="#2a2a2a", fin="RUBBER")
    slots = [{"type": "SLOT", "length": 0.06, "width": 0.008, "center": [g * 0.4 + i * 0.022, 0.05],
              "angle_deg": 90} for g in (-1, 0, 1) for i in (-1, 0, 1)]
    for sy in (-1, 1):
        part(a, "apron", [R(1.38, 0.1, (0, 0.05))], 0.02, loc=(0, sy * 0.335 - 0.01, 0.61), plane="XZ",
             cuts=[thru(slots, 0.02)], col=WHITE, rough=0.4, **PL)
    for sx in (-1, 1):
        box(a, "apron_side", (0.02, 0.63, 0.1), (sx * 0.71, 0, 0.61), col=WHITE, rough=0.4, **PL)
    box(a, "end_panel", (0.012, 0.63, 0.42), (0.71, 0, 0.19), col=WHITE, rough=0.4, **PL)


def sink_counter(a, L=2.1):
    """원점 = 바닥, 길이 중심. 뒷벽 y=0, 앞은 -Y."""
    box(a, "plinth", (L - 0.04, 0.5, 0.08), (0, -0.31, 0), col="#2a2b2d", **PL)
    box(a, "carcass", (L - 0.04, 0.56, 0.74), (0, -0.3, 0.08), col="#f3f3f1", rough=0.35, **PL)
    n = 4
    dw = (L - 0.04) / n
    for i in range(n):
        x = -(L - 0.04) / 2 + dw * (i + 0.5)
        plate(a, "door", dw - 0.006, 0.72, 0.018, y=-0.58, x=x, z=0.45, col="#f7f7f5", rough=0.3, fillet=0.002,
              **PL)
        hx = x + (dw / 2 - 0.09) * (1 if i % 2 == 0 else -1)
        plate(a, "pull", 0.12, 0.032, 0.002, y=-0.598, x=hx, z=0.75, col="#8d9093", rough=0.3, fillet=0.0008,
              **METAL)
    sx, sy = 0.25, -0.33
    textures.tag(box(a, "top", (L, 0.62, 0.04), (0, -0.31, 0.82), col="#101113", rough=0.12, fillet=0.003,
                     cuts=[thru([R(0.46, 0.38, (sx, sy + 0.31))], 0.04)]), "granite_black")
    textures.tag(box(a, "backsplash", (L, 0.02, 0.06), (0, -0.01, 0.86), col="#101113", rough=0.12), "granite_black")
    part(a, "basin", [R(0.46, 0.38)], 0.18, loc=(sx, sy, 0.678), col=STEEL, rough=0.25, metal=1.0, **METAL,
         extra=[{"id": "hollow", "type": "SHELL", "thickness": 0.004, "open_faces": ["TOP"]}])
    part(a, "basin_rim", [R(0.5, 0.42), R(0.452, 0.372)], 0.003, loc=(sx, sy, 0.859), col=STEEL, rough=0.2,
         **METAL)
    cyl(a, "drain", 0.03, 0.003, (sx, sy, 0.682), "Z", col="#8f9193", **METAL)
    fx, fy = sx + 0.02, -0.075
    ch = dict(col=CHROME, rough=0.08, metallic=None)
    ch.pop("metallic")
    cyl(a, "faucet_base", 0.024, 0.05, (fx, fy, 0.86), "Z", fillet=0.004, **ch, **METAL)
    cyl(a, "faucet_riser", 0.013, 0.27, (fx, fy, 0.91), "Z", **ch, **METAL)
    part(a, "faucet_spout", [C(0.012)], 0.2, loc=(fx, fy, 1.17), plane="XZ", rot=(-192, 0, 0), **ch, **METAL)
    cyl(a, "faucet_elbow", 0.016, 0.03, (fx, fy, 1.158), "Z", fillet=0.004, **ch, **METAL)
    cyl(a, "faucet_head", 0.02, 0.06, (fx, fy - 0.2, 1.09), "Z", fillet=0.003, **ch, **METAL)
    box(a, "faucet_lever", (0.07, 0.014, 0.012), (fx + 0.05, fy, 0.93), fillet=0.003, **ch, **METAL)


def water_purifier(a):
    S = dict(fin="PLASTIC", col="#cfcac4", rough=0.28, metal=0.45)
    L = dict(fin="PLASTIC", col="#e3e1dd", rough=0.3)
    box(a, "plinth", (0.24, 0.46, 0.025), (0, 0.0, 0.02), col="#3b3c3e", **PL)
    for sx in (-1, 1):
        for cy in (-0.17, 0.19):
            cyl(a, "wheel", 0.02, 0.018, (sx * 0.1 - 0.009, cy, 0.02), "X", col="#222324", fin="RUBBER")
    box(a, "tower", (0.26, 0.25, 1.075), (0, 0.125, 0.045), fillet=0.006, **S)
    box(a, "front_lower", (0.256, 0.27, 0.575), (0, -0.125, 0.045), fillet=0.006, **S)
    slots = [{"type": "SLOT", "length": 0.2, "width": 0.005, "center": [0, -0.075 + i * 0.0125]} for i in range(13)]
    box(a, "tray", (0.25, 0.2, 0.012), (0, -0.155, 0.62), col="#bdb8b1", rough=0.35, **PL,
        cuts=[thru(slots, 0.012)])
    box(a, "tray_well", (0.24, 0.19, 0.003), (0, -0.155, 0.618), col="#3a3a3a", **PL)
    for x in (-0.045, 0.045):
        cyl(a, "tray_hole", 0.011, 0.002, (x, -0.2, 0.6315), "Z", col="#1b1b1b", **PL)
    box(a, "tray_step", (0.256, 0.06, 0.03), (0, -0.03, 0.62), **S)
    plate(a, "nook", 0.25, 0.26, 0.004, y=0.0, z=0.76, **L)
    box(a, "head", (0.26, 0.29, 0.26), (0, -0.115, 0.86), fillet=0.012, **S)
    yf = -0.26
    plate(a, "face", 0.248, 0.235, 0.002, y=yf, z=0.985, col="#d6d2cc", rough=0.18, metal=0.3, **PL)
    yy = yf - 0.002
    plate(a, "face_dots", 0, 0, 0.0006, y=yy, z=0.985, col="#55585a", **PL,
          shapes=[C(0.0035, (x, z)) for x, z in ((-0.085, 0.01), (-0.085, -0.035), (-0.035, 0.03), (-0.035, -0.03),
                                                  (0.02, 0.035), (0.05, 0.035), (0.02, -0.03), (0.05, -0.03),
                                                  (0.082, -0.03), (0.082, 0.045))])
    for x, z, label in ((-0.085, -0.052, "온수"), (-0.035, -0.047, "온수잠금"), (0.02, -0.047, "정수"),
                        (0.05, -0.047, "냉수"), (0.082, -0.047, "용량"), (-0.085, -0.007, "절전")):
        text(a, label, (x, yy - 0.0006, 0.985 + z), 0.0055, "#5f6163", bold=False)
    plate(a, "leds", 0, 0, 0.0006, y=yy, z=0.985, col="#ffffff", emit=1.5, **PL,
          shapes=[R(0.002, 0.008, (0.058, -0.03)), R(0.002, 0.008, (-0.077, -0.035))])
    for x in (-0.05, 0.05):
        plate(a, "paddle", 0.046, 0.105, 0.012, y=-0.004, x=x, z=0.775, fillet=0.003, **L)
        plate(a, "paddle_cap", 0.046, 0.012, 0.013, y=-0.004, x=x, z=0.834, col="#4a4744", **PL)
        cyl(a, "nozzle", 0.009, 0.022, (x, -0.11, 0.84), "Z", col="#b9bcc0", **METAL)
    plate(a, "sticker", 0.03, 0.035, 0.0005, y=-0.004, x=-0.05, z=0.685, col="#f6f6f4", **PL)
    plate(a, "sticker_red", 0.026, 0.006, 0.0007, y=-0.004, x=-0.05, z=0.697, col="#c62b25", **PL)
    box(a, "side_grip", (0.003, 0.03, 0.07), (-0.1295, -0.14, 0.52), col="#8d8a85", **PL)
    yl = -0.26
    plate(a, "energy_label", 0.04, 0.055, 0.0006, y=yl, x=0.085, z=0.12, col="#f4f4f2", **PL)
    plate(a, "energy_arc", 0, 0, 0.0008, y=yl, x=0.085, z=0.13, col="#3aa655", **PL, shapes=[R(0.03, 0.008)])
    plate(a, "energy_arc2", 0, 0, 0.0008, y=yl, x=0.093, z=0.139, col="#e0a41c", **PL, shapes=[R(0.012, 0.006)])
    plate(a, "status_dots", 0, 0, 0.0006, y=yl, z=0.075, x=-0.06, col="#8a8783", **PL,
          shapes=[C(0.004, (i * 0.013, 0)) for i in range(4)])
    plate(a, "seam", 0.0015, 0.55, 0.0005, y=yl, x=-0.118, z=0.33, col="#8e8a84", **PL)


def lectern(a):
    """전자교탁: 상판에 모니터가 들어간 교탁. 옆판은 위가 넓은 사다리꼴, 윗면은 곡면."""
    CREAM, BLK = "#eadc9f", "#26282b"
    P = dict(rough=0.3, **PL)
    prof = [(-0.30, 0.03), (0.26, 0.03), (0.46, 1.10), (0.20, 1.22), (-0.13, 1.245), (-0.38, 1.16)]
    cy, cz = sum(p[0] for p in prof) / 6, sum(p[1] for p in prof) / 6
    inner = [(cy + (y - cy) * 0.8, cz + (z - cz) * 0.87) for y, z in prof]
    for sx in (-1, 1):
        part(a, "side_frame", poly(prof, 0.1), 0.07, loc=(sx * 0.325 - 0.035, 0, 0), plane="YZ", col=BLK, rough=0.5,
             **PL)
        part(a, "side_panel", poly(inner, 0.08), 0.012, loc=(-0.372 if sx < 0 else 0.36, 0, 0), plane="YZ",
             col=CREAM, **P)
    core = [(-0.28, 0.04), (0.21, 0.04), (0.21, 0.14), (0.13, 0.24), (0.11, 0.62), (0.23, 1.0), (0.38, 1.09),
            (0.16, 1.18), (-0.13, 1.2), (-0.35, 1.13)]
    part(a, "core", poly(core, 0.03), 0.58, loc=(-0.29, 0, 0), plane="YZ", col=CREAM, **P)
    deck = [(-0.40, 1.165), (-0.13, 1.25), (0.20, 1.24), (0.54, 1.135), (0.535, 1.10), (0.20, 1.2), (-0.13, 1.21),
            (-0.395, 1.13)]
    part(a, "deck", poly(deck, 0.012, 3), 0.60, loc=(-0.30, 0, 0), plane="YZ", col=CREAM, **P)
    box(a, "monitor_frame", (0.50, 0.38, 0.03), (0, 0.04, 1.228), col="#d9cfa9", fillet=0.006, **P)
    box(a, "monitor_glass", (0.46, 0.34, 0.004), (0, 0.04, 1.258), col="#0d1013", rough=0.05, **PL)
    box(a, "monitor_screen", (0.40, 0.27, 0.001), (0, 0.04, 1.262), col="#1b2733", rough=0.08, **PL)
    cyl(a, "speaker", 0.078, 0.03, (-0.13, 0.19, 0.93), "Y", col=BLK, **PL)
    cyl(a, "speaker_cone", 0.052, 0.034, (-0.13, 0.19, 0.93), "Y", col="#3b3e42", **PL)
    cyl(a, "speaker_cap", 0.016, 0.037, (-0.13, 0.19, 0.93), "Y", col=BLK, **PL)
    for i in range(12):
        z = 0.27 + i * 0.028
        box(a, "rib", (0.26, 0.008, 0.006), (0.1, 0.116 + (0.13 - 0.116) * max(0, (0.3 - z) / 0.06), z), col="#ddd3ae", **P)
    for x in (-0.2, 0.2):
        box(a, "hinge", (0.045, 0.04, 0.03), (x, 0.42, 1.085), col=BLK, **PL)
    part(a, "sticker", [R(0.04, 0.05, (-0.03, 0.7))], 0.001, loc=(-0.3732, 0, 0), plane="YZ", col="#f2d21b", **PL)
    part(a, "sticker_mark", [C(0.012, (-0.03, 0.708))], 0.001, loc=(-0.3738, 0, 0), plane="YZ", col="#1d1d1d", **PL)
    box(a, "foot", (0.56, 0.5, 0.03), (0, -0.02, 0.0), col=BLK, **PL)


def orange_cabinet(a):
    O = "#d9902f"
    box(a, "body", (0.42, 0.48, 0.8), (0, 0, 0), col=O, rough=0.4, **PL)
    plate(a, "door", 0, 0, 0.016, y=-0.24, z=0.4, col=O, rough=0.4, shapes=[R(0.4, 0.76), R(0.3, 0.62)],
          fillet=0.002, **PL)
    plate(a, "glass", 0.3, 0.62, 0.004, y=-0.242, z=0.4, col="#3a2c1c", rough=0.05, alpha=0.6, **PL)
    plate(a, "label", 0.06, 0.02, 0.001, y=-0.256, x=0.14, z=0.75, col="#f1f1f1", **PL)


def led_panel(a):
    box(a, "frame", (1.2, 0.3, 0.012), (0, 0, -0.012), col="#d5d7d9", rough=0.3, **METAL)
    box(a, "diffuser", (1.16, 0.26, 0.002), (0, 0, -0.0135), col="#ffffff", emit=3.0, **PL)


def ceiling_fan(a):
    import math as _m
    W = dict(fin="BRUSHED_METAL", col="#eeeeec", rough=0.35)
    box(a, "mount", (0.2, 0.2, 0.02), (0, 0, -0.02), col="#cfd1d2", rot=(0, 0, 45), **PL)
    cyl(a, "stem", 0.018, 0.12, (0, 0, -0.14), "Z", col="#8f9193", **METAL)
    cyl(a, "motor", 0.075, 0.1, (0, 0, -0.24), "Z", col="#3c3f42", rough=0.4, fillet=0.01, **PL)
    cyl(a, "hub", 0.045, 0.04, (0, 0, -0.28), "Z", col="#4a4d50", **PL)
    part(a, "blades", [{"type": "SLOT", "length": 0.19, "width": 0.115, "center": [0.14, 0.02], "angle_deg": 12}],
         0.005, loc=(0, 0, -0.272), col="#7f8992", rough=0.2, **PL,
         extra=[{"id": "x3", "type": "PATTERN", "pattern_type": "CIRCULAR", "count": 3, "axis": "Z"}])
    for r, z in ((0.1, -0.346), (0.15, -0.34), (0.2, -0.33), (0.245, -0.31), (0.262, -0.275), (0.262, -0.235),
                 (0.245, -0.2), (0.19, -0.18)):
        part(a, "ring", [C(0.0022, (r, 0))], 0, loc=(0, 0, z + 0.002), plane="XZ",
             revolve={"axis": "Z", "segments": 64}, **W)
    n = 32

    def radial(r0, r1):
        mid, ln = (r0 + r1) / 2, r1 - r0
        return [{"type": "SLOT", "length": ln, "width": 0.0032, "angle_deg": 360 * i / n,
                 "center": [mid * _m.cos(_m.radians(360 * i / n)), mid * _m.sin(_m.radians(360 * i / n))]}
                for i in range(n)]

    part(a, "spokes_bottom", radial(0.062, 0.25), 0.003, loc=(0, 0, -0.345), **W)
    part(a, "spokes_top", radial(0.13, 0.25), 0.003, loc=(0, 0, -0.197), **W)
    part(a, "spokes_side", [C(0.0018, (0.262 * _m.cos(_m.radians(360 * i / n)), 0.262 * _m.sin(_m.radians(360 * i / n))))
                            for i in range(n)], 0.13, loc=(0, 0, -0.33), **W)
    cyl(a, "cap", 0.065, 0.016, (0, 0, -0.352), "Z", col="#dcdedf", fillet=0.004, **PL)
    part(a, "cap_vents", [{"type": "SLOT", "length": 0.05, "width": 0.005, "center": [0, -0.02 + i * 0.013]}
                          for i in range(4)], 0.001, loc=(0, 0, -0.353), col="#6a6d70", **PL)


def projector_board(a):
    """원점 = 화이트보드 중심. 벽 y=0, 앞은 -Y."""
    plate(a, "board", 2.4, 1.2, 0.02, col="#f7f8f6", rough=0.12, **PL)
    plate(a, "board_frame", 0, 0, 0.026, col=ALU, rough=0.3, shapes=[R(2.45, 1.25), R(2.39, 1.19)], **METAL)
    box(a, "tray", (2.0, 0.07, 0.015), (0, -0.05, -0.64), col=ALU, rough=0.3, **METAL)
    P = dict(fin="PLASTIC", col="#f1f1ee", rough=0.35)
    plate(a, "mount_plate", 0.24, 0.3, 0.03, z=0.84, fillet=0.004, **P)
    box(a, "arm", (0.11, 0.46, 0.06), (0, -0.25, 0.86), fillet=0.008, **P)
    box(a, "arm_cover", (0.2, 0.14, 0.045), (0, -0.1, 0.815), fillet=0.008, **P)
    box(a, "body", (0.37, 0.4, 0.13), (0, -0.5, 0.73), fillet=0.02, **P)
    box(a, "mirror_hood", (0.2, 0.16, 0.035), (0, -0.4, 0.7), col="#1a1c1f", rough=0.15, fillet=0.006, **PL)
    box(a, "lens", (0.14, 0.1, 0.004), (0, -0.4, 0.697), col="#0c0d0f", rough=0.03, **PL)
    for sx in (-1, 1):
        box(a, "vent", (0.003, 0.16, 0.06), (sx * 0.186, -0.52, 0.765), col="#8f9193", **PL,
            cuts=[thru([{"type": "SLOT", "length": 0.14, "width": 0.005, "center": [0, 0.01 + i * 0.01]}
                        for i in range(5)], 0.003, plane="YZ")])
    plate(a, "keys", 0, 0, 0.002, y=-0.7, z=0.795, col="#bfc1c2", **PL,
          shapes=[C(0.006, (-0.12 + i * 0.02, 0)) for i in range(5)])
    box(a, "labels", (0.1, 0.05, 0.0006), (0.1, -0.6, 0.7295), col="#dfe0dd", **PL)
    cyl(a, "cable", 0.006, 0.12, (0.03, -0.06, 0.92), "Z", col="#222222", fin="RUBBER")


def room_sign(a):
    """돌출 명패. 원점 = 벽 부착점, -X 방향으로 돌출 (앞면 -Y, 양면)."""
    box(a, "bracket", (0.034, 0.036, 0.118), (-0.017, 0, -0.064), col="#c9ccd0", rough=0.3, fillet=0.003, **METAL)
    box(a, "bracket_lip", (0.012, 0.044, 0.118), (-0.04, 0, -0.064), col="#d6d8db", rough=0.3, **METAL)
    red = [(-0.36, -0.155), (-0.05, -0.155), (-0.05, 0.062), (-0.36, 0.062)]
    part(a, "red", poly(red, [0.055, 0, 0, 0]), 0.005, loc=(0, -0.0025, 0), plane="XZ", col="#c1121c", rough=0.15, **PL)
    white = [(-0.325, -0.11), (-0.02, -0.11), (-0.02, 0.095), (-0.325, 0.095)]
    logo = str(Path(__file__).parent / "tex" / "logo.png")
    for sgn in (-1, 1):
        y0 = -0.0075 if sgn < 0 else 0.0025          # 판 뒷면(-Y 쪽 판) / 앞면(+Y 쪽 판) 시작 위치
        part(a, "white", poly(white, [0.038, 0, 0, 0]), 0.005, loc=(0, y0, 0), plane="XZ", col="#f7f7f5", rough=0.3,
             **PL)
        yf = -0.0075 if sgn < 0 else 0.0075           # 바깥 면
        t = 0.0006
        part(a, "header", [R(0.305, 0.036, (-0.1725, 0.077))], t, loc=(0, yf - t if sgn < 0 else yf, 0), plane="XZ",
             col="#2a2342", rough=0.3, **PL)
        d = part(a, "logo", [C(0.029, (-0.058, 0.058))], 0.0012, loc=(0, yf - 0.0012 if sgn < 0 else yf, 0),
                 plane="XZ", col="#2f8f4a", **PL)
        phototex.apply(d, "logo", 0.3, path=logo, flip=sgn > 0)
        rz = 0 if sgn < 0 else 180
        yt = yf + sgn * 0.0008
        text(a, "과제연구C", (-0.175, yt, -0.022), 0.056, "#18181b", rot=(90, 0, rz), bold=False)
        text(a, "ISHS", (-0.135, yt, 0.077), 0.03, "#3d3270", rot=(90, 0, rz))


def outlet(a, x, z):
    plate(a, "outlet", 0.07, 0.115, 0.045, x=x, z=z, col="#f4f4f1", fillet=0.004, **PL)
    plate(a, "sockets", 0, 0, 0.002, y=-0.045, x=x, z=z, col="#e2e2de", **PL,
          shapes=[C(0.019, (0, 0.027)), C(0.019, (0, -0.027))])
    plate(a, "pins", 0, 0, 0.0025, y=-0.045, x=x, z=z, col="#222222", **PL,
          shapes=[C(0.0025, (sx * 0.009, sz * 0.027)) for sx in (-1, 1) for sz in (-1, 1)])


def trunking(a, length, outlets=()):
    """원점 = 길이 중심. 벽 y=0."""
    box(a, "duct", (length, 0.035, 0.06), (0, -0.0175, -0.03), col=ALU, rough=0.3, fillet=0.004, **METAL)
    for x in outlets:
        outlet(a, x, 0.0)


# ---------------------------------------------------------------- 스모크 테스트
if SMOKE:
    t = asm("T")
    o = part(t, "xz", [R(1, 2, (0, 1))], 0.2, plane="XZ", cuts=[thru([R(0.3, 0.3, (0, 1))], 0.2)], fillet=0.01)
    print("SMOKE XZ", [round(v, 3) for v in o.bound_box[0]], [round(v, 3) for v in o.bound_box[6]],
          len(o.data.polygons))
    o = part(t, "yz", [C(0.1)], 0.5, plane="YZ")
    print("SMOKE YZ", [round(v, 3) for v in o.bound_box[0]], [round(v, 3) for v in o.bound_box[6]])
    o = part(t, "pocket", [R(1, 1)], 0.2, plane="XZ", cuts=[{"shapes": [R(0.5, 0.5)], "offset": -0.02, "depth": 0.07}])
    import bmesh
    bm = bmesh.new(); bm.from_mesh(o.data); print("SMOKE pocket vol", round(bm.calc_volume(), 4), "expect 0.1875")
    a2 = asm("S"); room_sign(a2); chair(asm("C")); ceiling_fan(asm("F"))
    print("SMOKE ok", COUNT, round(time.time() - T0, 1))
    r = run("render_inspect", target="ALL", size=320, path=str(OUT / "smoke.png"))
    print("SMOKE inspect", r.get("warnings"))
    sys.exit(0)


# ---------------------------------------------------------------- 오브젝트별 개별 렌더
if MODE == "catalog":
    from mathutils import Vector
    MINTW, WHITEW, PINKW = "#d9efe2", "#f1f0ea", "#eccdbd"
    CATALOG = [
        ("01_VentController", vent_controller, "wall", MINTW), ("02_Switch_AllOff", switch_wide, "wall", MINTW),
        ("03_Switch_Quad", switch_quad, "wall", MINTW), ("04_Switch_Single", switch_single, "wall", PINKW),
        ("05_EvacuationMap", evac_map, "wall", MINTW), ("06_ACController", ac_controller, "wall", MINTW),
        ("07_ExtinguisherBox", ext_box, "wall", PINKW), ("08_DeptBoard", dept_board, "wall", WHITEW),
        ("09_RoomSign", room_sign, "free", None),
        ("10_Outlet_Trunking", lambda a: trunking(a, 1.2, (-0.4, 0.4)), "wall", MINTW),
        ("11_Whiteboard_Projector", projector_board, "wall", MINTW), ("12_Door_EPS", eps_door, "floor", "#cfc8b4"),
        ("13_Door_Wood", wood_door, "floor", "#b9b5a8"), ("14_Window_Interior", interior_window, "free", None),
        ("15_Window_Blind", exterior_window, "free", None), ("16_Chair", chair, "floor", "#b9b5a8"),
        ("17_LabTable", lab_table, "floor", "#b9b5a8"), ("18_SinkCounter", sink_counter, "floor", "#b9b5a8"),
        ("19_WaterPurifier", water_purifier, "floor", "#cfc8b4"), ("20_Lectern", lectern, "floor", "#b9b5a8"),
        ("21_OrangeCabinet", orange_cabinet, "floor", "#b9b5a8"), ("22_LEDPanel", led_panel, "ceil", "#f3f2ee"),
        ("23_CeilingFan", ceiling_fan, "ceil", "#f3f2ee"),
    ]

    def bbox(objs):
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ Vector(c) for o in objs if o.type in {"MESH", "FONT"} for c in o.bound_box]
        lo = Vector([min(p[i] for p in pts) for i in range(3)])
        hi = Vector([max(p[i] for p in pts) for i in range(3)])
        return lo, hi

    items = []
    for i, (name, fn, kind, backcol) in enumerate(CATALOG):
        if len(ARGS) > 3 and ARGS[3] != "all":
            lo_i, hi_i = (int(v) for v in ARGS[3].split("-"))
            if not lo_i <= int(name[:2]) <= hi_i:
                continue
        a = asm(name)
        fn(a)
        lo, hi = bbox(a.children_recursive)
        size = hi - lo
        mid = (lo + hi) / 2
        bd = asm(name + "_backdrop")
        m = max(0.12, 0.3 * max(size))
        if kind == "wall":
            textures.tag(plate(bd, "wall", size.x + 2 * m, size.z + 2 * m, 0.02, x=mid.x, z=mid.z, y=0.02,
                               col=backcol, rough=0.7, **PL), "paint")
        elif kind == "floor":
            tex = "terrazzo" if backcol == "#cfc8b4" else "vinyl"
            textures.tag(box(bd, "floor", (size.x + 2 * m, size.y + 2 * m, 0.02), (mid.x, mid.y, -0.02), col=backcol,
                             rough=0.45, **PL), tex)
        elif kind == "ceil":
            textures.tag(box(bd, "ceiling", (size.x + 2 * m, size.y + 2 * m, 0.02), (mid.x, mid.y, 0.0), col=backcol,
                             rough=0.9, **PL), "ceiling_tile")
        off = Vector(((i % 6) * 5.0, (i // 6) * 5.0, 1.5 if kind in {"wall", "ceil", "free"} else 0.0))
        a.location = bd.location = off
        items.append((name, a, bd, kind))
    print("TEXTURED", textures.auto())
    print("BUILD", COUNT, "seconds", round(time.time() - T0, 1))

    scene = bpy.context.scene
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.82, 0.85, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.45
    cam = bpy.data.objects.new("Cam_Object", bpy.data.cameras.new("Cam_Object"))
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    lamps = []
    for nm in ("Key", "Fill", "Top"):
        lamp = bpy.data.objects.new("Light_" + nm, bpy.data.lights.new("Light_" + nm, "AREA"))
        bpy.context.collection.objects.link(lamp)
        lamps.append(lamp)
    scene.render.resolution_x, scene.render.resolution_y = 1200, 900
    scene.view_settings.view_transform = "AgX"
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
    VIEW = {"wall": (-0.55, -1, 0.3), "floor": (-0.75, -1, 0.5), "ceil": (-0.6, -1, -0.5), "free": (-0.5, -1, 0.22)}
    renderable = [o for o in scene.objects if o.type in {"MESH", "FONT"}]
    (OUT / "glb").mkdir(exist_ok=True)
    SPIN = len(ARGS) > 4 and ARGS[4] == "spin"      # spin: 회전 렌더만 (blend/glb 저장 안 함)
    blend = OUT / "objects.blend"
    if not SPIN:
        bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    scene.eevee.taa_render_samples = 16
    for name, a, bd, kind in items:
        own = set(a.children_recursive)
        keep = own | set(bd.children_recursive)
        for o in renderable:
            o.hide_render = o not in keep
        lo, hi = bbox(own)
        c, r = (lo + hi) / 2, (hi - lo).length / 2
        d = Vector(VIEW[kind]).normalized()
        dist = r / math.sin(math.radians(14.2)) * 1.02
        cam.location = c + d * dist
        cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam.data.lens, cam.data.clip_start, cam.data.clip_end = 50, dist * 0.05, dist * 20
        zs = -1 if kind == "ceil" else 1
        for lamp, v, e in zip(lamps, ((-1.3, -2.0, 1.5 * zs), (2.0, -1.4, 0.4 * zs), (0.3, -0.6, 2.2 * zs)),
                              (70, 30, 35)):
            lamp.location = c + Vector(v) * r
            lamp.rotation_euler = (c - lamp.location).to_track_quat("-Z", "Y").to_euler()
            lamp.data.size, lamp.data.energy = r * 1.2, e * r * r
        if SPIN:
            import json
            import shutil
            scene.render.resolution_x, scene.render.resolution_y = 640, 480
            scene.render.image_settings.file_format = "JPEG"
            scene.render.image_settings.quality = 86
            sd = OUT / "spin" / name
            if (sd / "meta.json").exists():
                continue
            sd.mkdir(parents=True, exist_ok=True)
            base = math.atan2(d.x, -d.y)
            azs = [math.radians(-60 + 10 * k) for k in range(13)] if kind == "wall" else \
                [base + math.radians(15 * k) for k in range(24)]
            els = {"wall": (-12, 12, 36), "floor": (7, 24, 44), "ceil": (-48, -30, -12), "free": (-18, 8, 32)}[kind]
            for e, el in enumerate(els):
                for k, ang in enumerate(azs):
                    ce = math.cos(math.radians(el))
                    dk = Vector((math.sin(ang) * ce, -math.cos(ang) * ce, math.sin(math.radians(el))))
                    cam.location = c + dk * dist
                    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
                    if (sd / f"e{e}_a{k:02d}.jpg").exists():
                        continue
                    scene.render.filepath = str(sd / f"e{e}_a{k:02d}.jpg")
                    bpy.ops.render.render(write_still=True)
            (sd / "meta.json").write_text(json.dumps({"az": len(azs), "el": 3, "loop": kind != "wall"}))
            print("SPUN", name, flush=True)
            continue
        scene.render.resolution_x, scene.render.resolution_y = 1200, 900
        scene.render.image_settings.file_format = "PNG"
        scene.render.filepath = str(OUT / f"{name}.png")
        bpy.ops.render.render(write_still=True)
        bpy.ops.object.select_all(action="DESELECT")
        for o in own:
            o.select_set(True)
        a.select_set(True)
        try:
            bpy.ops.export_scene.gltf(filepath=str(OUT / "glb" / f"{name}.glb"), use_selection=True, export_apply=True)
        except Exception as exc:
            print("GLB FAILED", name, exc)
        print("OBJECT", name, [round(v, 3) for v in (hi - lo)])
    for o in renderable:
        o.hide_render = False
    if not SPIN:
        bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    print("DONE", COUNT, "seconds", round(time.time() - T0, 1))
    sys.exit(0)

# ---------------------------------------------------------------- 실 배치
RX, RY, H, WT = 6.0, 4.2, 2.7, 0.15  # 실 내부 크기, 벽 두께
CX1 = 10.0  # 복도 벽 끝

props = asm("Props")
shell = asm("Room")

# 문·창 조립체 (벽 개구부 치수를 돌려받음)
a = place(asm("Door_GwajeC", props), (1.05, -WT, 0))
door_cut = wood_door(a)
a = place(asm("Door_EPS", props), (7.45, -WT, 0))
eps_cut = eps_door(a)
a = place(asm("Window_Interior", props), (3.7, -WT, 1.65))
iw = interior_window(a)
a = place(asm("Window_Exterior_Blind", props), (2.3, RY, 1.75))
exterior_window(a)

# 벽
corr_cuts = [R(door_cut[0], door_cut[1] + 0.1, (1.05, door_cut[1] / 2 - 0.05)),
             R(eps_cut[0], eps_cut[1] + 0.1, (7.45, eps_cut[1] / 2 - 0.05)),
             R(iw[0], iw[1], (3.7, 1.65))]
wall_len = CX1 + WT
wcx = (CX1 - WT) / 2
part(shell, "wall_corridor", [R(wall_len, H, (wcx, H / 2))], WT, loc=(0, -WT, 0), plane="XZ",
     cuts=[thru(corr_cuts, WT)], col=MINT, rough=0.7, **PL)
for name, z0, z1, col in (("paint_white", 1.2, H, "#f1f0ea"), ("paint_pink", 0.1, 1.2, "#eccdbd"),
                          ("baseboard", 0.0, 0.1, BLACK)):
    part(shell, f"corridor_{name}", [R(wall_len, z1 - z0, (wcx, (z0 + z1) / 2))], 0.005, loc=(0, -WT - 0.005, 0),
         plane="XZ", cuts=[thru(corr_cuts, 0.005)], col=col, rough=0.7, **PL)
part(shell, "wall_back", [R(RX + 2 * WT, H, (RX / 2, H / 2))], WT, loc=(0, RY, 0), plane="XZ",
     cuts=[thru([R(1.6, 1.2, (2.3, 1.75))], WT)], col=MINT, rough=0.7, **PL)
box(shell, "wall_left", (WT, RY, H), (-WT / 2, RY / 2, 0), col=MINT, rough=0.7, **PL)
box(shell, "wall_right", (WT, RY, H), (RX + WT / 2, RY / 2, 0), col=MINT, rough=0.7, **PL)
box(shell, "floor_room", (RX, RY, 0.05), (RX / 2, RY / 2, -0.05), col="#b9b5a8", rough=0.55, **PL)
box(shell, "floor_corridor", (wall_len, 2.2, 0.05), (wcx, -WT - 1.1, -0.05), col="#cfc8b4", rough=0.4, **PL)
box(shell, "floor_corridor_border", (wall_len, 0.3, 0.002), (wcx, -WT - 0.15, 0), col="#3c3a38", rough=0.4, **PL)
for _o in shell.children:
    _n = _o.name
    textures.tag(_o, "vinyl" if "floor_room" in _n else "terrazzo_dark" if "border" in _n else "terrazzo"
                 if "floor_corridor" in _n else "paint")
box(shell, "floor_door_sill", (0.9, WT, 0.004), (1.05, -WT / 2, -0.002), col="#8c8f92", **METAL)
# 실내 걸레받이
bb_cut = [R(door_cut[0], 0.3, (1.05, 0.05))]
part(shell, "base_front", [R(RX, 0.1, (RX / 2, 0.05))], 0.008, loc=(0, 0, 0), plane="XZ", cuts=[thru(bb_cut, 0.008)],
     col=BLACK, **PL)
part(shell, "base_back", [R(RX, 0.1, (RX / 2, 0.05))], 0.008, loc=(0, RY - 0.008, 0), plane="XZ", col=BLACK, **PL)
box(shell, "base_left", (0.008, RY, 0.1), (0.004, RY / 2, 0), col=BLACK, **PL)
box(shell, "base_right", (0.008, RY, 0.1), (RX - 0.004, RY / 2, 0), col=BLACK, **PL)
ceiling = asm("Ceiling", shell)
textures.tag(box(ceiling, "ceiling_slab", (RX, RY, 0.03), (RX / 2, RY / 2, H), col="#f3f2ee", rough=0.9, **PL),
             "ceiling_tile")

# 실내, 문 옆 벽 (복도 벽의 실내면 y=0, +Y를 향함 -> 180도 회전)
a = place(asm("EvacuationMap", props), (2.05, 0, 1.78), 180); evac_map(a)
a = place(asm("VentController", props), (1.84, 0, 1.36), 180); vent_controller(a)
a = place(asm("Switch_AllOff", props), (1.97, 0, 1.36), 180); switch_wide(a)
a = place(asm("Switch_Quad", props), (2.12, 0, 1.36), 180); switch_quad(a)
a = place(asm("ExtinguisherBox_Room", props), (2.0, 0, 0.72), 180); ext_box(a)
a = place(asm("Chair_Door", props), (2.55, 0.4, 0), 180); chair(a)

# 뒷벽 (y=RY, -Y를 향함)
a = place(asm("Pillar", props), (3.3, RY, 0))
box(a, "pillar", (0.08, 0.08, H), (0, -0.04, 0), col=ALU, rough=0.3, **METAL)
a = place(asm("ACController_1", props), (3.55, RY, 1.4)); ac_controller(a, "16.0°")
a = place(asm("ACController_2", props), (3.69, RY, 1.4)); ac_controller(a, "15.5°")
a = place(asm("SinkCounter", props), (4.95, RY, 0)); sink_counter(a, 2.1)
a = place(asm("Trunking_Back", props), (4.67, RY, 1.02)); trunking(a, 2.6, (-1.2, 0.35))
a = place(asm("LabTable", props), (3.5, 3.05, 0), 90); lab_table(a)
a = place(asm("Chair_Table", props), (2.85, 3.0, 0), 90); chair(a)

# 오른쪽 벽 (x=RX, -X를 향함 -> -90도 회전: 로컬 -Y가 월드 -X)
a = place(asm("AirPurifier", props), (RX - 0.4, 1.1, 0), -90); lectern(a)
a = place(asm("OrangeCabinet", props), (RX - 0.26, 1.75, 0), -90); orange_cabinet(a)
a = place(asm("Trunking_Right", props), (RX, 1.6, 1.0), -90); trunking(a, 2.4, (1.1,))

# 왼쪽 벽 (x=0, +X를 향함 -> 90도 회전)
a = place(asm("Whiteboard_Projector", props), (0, 2.2, 1.5), 90); projector_board(a)

# 천장
for i, (x, y) in enumerate(((1.9, 1.2), (4.3, 1.2), (1.9, 3.0), (4.3, 3.0))):
    a = place(asm(f"LEDPanel_{i + 1}", props), (x, y, H)); led_panel(a)
a = place(asm("CeilingFan", props), (3.1, 2.1, H)); ceiling_fan(a)

# 복도 쪽 벽면 (y=-WT, -Y를 향함)
yc = -WT - 0.005
a = place(asm("RoomSign", props), (1.62, yc, 2.2), 90); room_sign(a)
a = place(asm("DeptBoard", props), (5.45, yc, 1.62)); dept_board(a)
a = place(asm("Switch_Corridor", props), (8.25, yc, 1.25)); switch_single(a)
a = place(asm("ExtinguisherBox_Corridor", props), (9.15, yc, 0.75)); ext_box(a)
a = place(asm("WaterPurifier", props), (8.85, yc - 0.3, 0)); water_purifier(a)

print("TEXTURED", textures.auto())
print("BUILD", COUNT, "seconds", round(time.time() - T0, 1))

# ---------------------------------------------------------------- 검수·조명·저장
checks = {}
for target in ("Chair_Table", "SinkCounter", "WaterPurifier", "CeilingFan", "AirPurifier", "Door_GwajeC",
               "DeptBoard", "EvacuationMap", "Whiteboard_Projector", "LabTable"):
    try:
        r = run("render_inspect", target=target, size=256, path=str(OUT / f"inspect_{target}.png"))
        kinds = {}
        for w in r.get("warnings") or []:
            if w.get("kind") != "overlap" and not w.get("object", "").endswith(tuple(f"text{s}" for s in [""] + [f".{i}" for i in range(1, 60)])):
                kinds.setdefault(w.get("kind"), []).append(w.get("object") or w.get("objects"))
        checks[target] = kinds
    except Exception as exc:  # 검수 실패는 모델 저장을 막지 않는다
        checks[target] = f"ERR {exc}"
print("INSPECT", checks)

scene = bpy.context.scene
world = bpy.data.worlds.new("World") if not scene.world else scene.world
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs[0].default_value = (0.85, 0.88, 0.92, 1)
bg.inputs[1].default_value = 0.35


def area(name, loc, power, size, rot=(0, 0, 0)):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size = power, size
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler = loc, tuple(math.radians(v) for v in rot)
    return o


for i, (x, y) in enumerate(((1.9, 1.2), (4.3, 1.2), (1.9, 3.0), (4.3, 3.0))):
    area(f"Light_Room_{i + 1}", (x, y, H - 0.05), 22, 0.8)
for i, x in enumerate((1.5, 5.0, 8.5)):
    area(f"Light_Corridor_{i + 1}", (x, -1.2, 2.6), 35, 1.0)

CAMS = {}


def camera(name, loc, target, lens=24):
    d = bpy.data.cameras.new(name)
    d.lens, d.clip_start = lens, 0.02
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = loc
    from mathutils import Vector
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    CAMS[name] = o
    return o


camera("Cam_Overview", (10.5, -8.5, 9.0), (4.2, 1.0, 0.6), 30)
camera("Cam_Room_Back", (0.7, 0.5, 1.6), (4.6, 4.2, 1.1), 18)
camera("Cam_Room_Door", (5.3, 3.4, 1.6), (1.6, 0.0, 1.25), 20)
camera("Cam_Room_Left", (5.2, 0.9, 1.5), (0.0, 2.6, 1.6), 20)
camera("Cam_Corridor_A", (3.2, -2.3, 1.55), (2.9, -0.15, 1.5), 16)
camera("Cam_Corridor_B", (6.9, -2.3, 1.45), (8.3, -0.15, 1.0), 20)
camera("Cam_Ceiling", (4.9, 0.8, 0.9), (2.6, 2.3, 2.7), 18)
scene.camera = CAMS["Cam_Room_Back"]
scene.render.resolution_x, scene.render.resolution_y = 1600, 1000
scene.view_settings.view_transform = "AgX"
blend = OUT / "gwaje_yeongu_C.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
print("SAVED", blend)

engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
scene.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in engines else "BLENDER_EEVEE_NEXT"
for name, cam in CAMS.items():
    for o in ceiling.children:
        o.hide_render = name == "Cam_Overview"
    scene.camera = cam
    scene.render.filepath = str(OUT / f"render_{name}.png")
    try:
        bpy.ops.render.render(write_still=True)
        print("RENDER", name)
    except Exception as exc:
        print("RENDER FAILED", name, exc)
for o in ceiling.children:
    o.hide_render = False
bpy.ops.wm.save_as_mainfile(filepath=str(blend))
try:
    bpy.ops.export_scene.gltf(filepath=str(OUT / "gwaje_yeongu_C.glb"), export_apply=True)
    print("GLB ok")
except Exception as exc:
    print("GLB FAILED", exc)
print("DONE", COUNT, "seconds", round(time.time() - T0, 1))
