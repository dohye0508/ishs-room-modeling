# 사진을 보고 맞춘 절차적 질감. Object 좌표 기반이라 UV가 필요 없다.
#   textures.tag(obj, kind, axis=None, scale=1.0)  파트의 재질을 질감 버전으로 교체
#   textures.auto()                                  tag 하지 않은 재질을 프리셋에 맞춰 처리
import bpy

_cache = {}


def _lin(hexcol):
    h = hexcol.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def _shade(c, f):
    return (min(c[0] * f, 1), min(c[1] * f, 1), min(c[2] * f, 1), 1.0)


class G:
    """노드 그래프 작성 도우미"""

    def __init__(self, mat):
        self.nt = mat.node_tree
        self.nodes, self.links = self.nt.nodes, self.nt.links
        self.bsdf = self.nodes.get("Principled BSDF")
        self.base = tuple(self.bsdf.inputs["Base Color"].default_value)
        self.rough = self.bsdf.inputs["Roughness"].default_value

    def put(self, inp, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.links.new(v, inp)
        else:
            inp.default_value = v

    def coords(self, scale=(1, 1, 1)):
        tc, mp = self.nodes.new("ShaderNodeTexCoord"), self.nodes.new("ShaderNodeMapping")
        self.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        mp.inputs["Scale"].default_value = scale
        return mp.outputs["Vector"]

    def noise(self, vec, scale, detail=2.0, rough=0.5):
        n = self.nodes.new("ShaderNodeTexNoise")
        self.links.new(vec, n.inputs["Vector"])
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        n.inputs["Roughness"].default_value = rough
        return n.outputs[0]

    def voronoi(self, vec, scale):
        n = self.nodes.new("ShaderNodeTexVoronoi")
        self.links.new(vec, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        return n.outputs["Distance"], n.outputs["Color"]

    def math(self, op, a, b=None):
        n = self.nodes.new("ShaderNodeMath")
        n.operation = op
        self.put(n.inputs[0], a)
        if b is not None:
            self.put(n.inputs[1], b)
        return n.outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        m = self.nodes.new("ShaderNodeMix")
        m.data_type, m.blend_type = "RGBA", blend
        self.put(m.inputs[0], fac)
        self.put(m.inputs[6], a)
        self.put(m.inputs[7], b)
        return m.outputs[2]

    def ramp(self, fac, lo, hi):
        """fac 을 lo..hi 구간에서 0..1 로 펴 준다"""
        n = self.nodes.new("ShaderNodeMapRange")
        self.put(n.inputs[0], fac)
        n.inputs[1].default_value, n.inputs[2].default_value = lo, hi
        return n.outputs[0]

    def specks(self, vec, scale, density, size):
        """보로노이 셀 중 일부만 골라 낸 점/칩 마스크 (0 또는 1)"""
        dist, col = self.voronoi(vec, scale)
        sep = self.nodes.new("ShaderNodeSeparateColor")
        self.links.new(col, sep.inputs[0])
        pick = self.math("GREATER_THAN", sep.outputs[0], 1 - density)
        near = self.math("LESS_THAN", dist, size)
        return self.math("MULTIPLY", pick, near)

    def seams(self, vec, width, height, mortar=0.003, offset=0.0):
        n = self.nodes.new("ShaderNodeTexBrick")
        n.offset, n.squash = offset, 1.0
        self.links.new(vec, n.inputs["Vector"])
        n.inputs["Scale"].default_value = 1.0
        n.inputs["Mortar Size"].default_value = mortar
        n.inputs["Mortar Smooth"].default_value = 0.0
        n.inputs["Brick Width"].default_value, n.inputs["Row Height"].default_value = width, height
        return n.outputs["Fac"]

    def color(self, v):
        self.put(self.bsdf.inputs["Base Color"], v)

    def roughness(self, v):
        self.put(self.bsdf.inputs["Roughness"], v)

    def bump(self, height, strength, distance=0.001):
        b = self.nodes.new("ShaderNodeBump")
        b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = strength, distance
        self.links.new(height, b.inputs["Height"])
        self.links.new(b.outputs[0], self.bsdf.inputs["Normal"])


def _grain(axis, along, across):
    return tuple(along if "XYZ"[i] == axis else across for i in range(3))


def _paint(g, axis, s):
    v = g.coords()
    blot = g.noise(v, 2.2 * s, 5, 0.6)
    g.color(g.mix(g.ramp(blot, 0.3, 0.7), _shade(g.base, 0.9), _shade(g.base, 1.04)))
    fine = g.noise(v, 260 * s, 2)
    roller = g.noise(v, 45 * s, 3)
    g.bump(g.math("ADD", fine, g.math("MULTIPLY", roller, 0.6)), 0.12)
    g.roughness(g.math("ADD", 0.55, g.math("MULTIPLY", blot, 0.25)))


def _plastic(g, axis, s):
    v = g.coords()
    g.color(g.mix(g.ramp(g.noise(v, 7 * s, 3), 0.3, 0.7), _shade(g.base, 0.94), _shade(g.base, 1.03)))
    g.bump(g.noise(v, 180 * s, 2), 0.05)
    g.roughness(g.math("ADD", max(g.rough - 0.05, 0.05), g.math("MULTIPLY", g.noise(v, 12 * s, 2), 0.12)))


def _wood(g, axis, s):
    v = g.coords(_grain(axis, 0.05, 1.0))
    fine = g.noise(v, 55 * s, 4, 0.65)
    band = g.noise(v, 7 * s, 2)
    ring = g.math("FRACT", g.math("MULTIPLY", g.noise(v, 2.2 * s, 2), 9.0))
    f = g.math("ADD", g.math("MULTIPLY", fine, 0.5), g.math("ADD", g.math("MULTIPLY", band, 0.3),
                                                           g.math("MULTIPLY", ring, 0.2)))
    g.color(g.mix(g.ramp(f, 0.3, 0.72), _shade(g.base, 0.62), _shade(g.base, 1.12)))
    g.bump(fine, 0.1)
    g.roughness(g.math("ADD", 0.35, g.math("MULTIPLY", fine, 0.25)))


def _brushed(g, axis, s):
    v = g.coords(_grain(axis, 0.01, 1.0))
    line = g.noise(v, 140 * s, 3, 0.7)
    cloud = g.noise(g.coords(), 3 * s, 3)
    g.color(g.mix(g.ramp(g.math("ADD", g.math("MULTIPLY", line, 0.7), g.math("MULTIPLY", cloud, 0.3)), 0.3, 0.7),
                  _shade(g.base, 0.8), _shade(g.base, 1.1)))
    g.bump(line, 0.06)
    g.roughness(g.math("ADD", max(g.rough - 0.08, 0.05), g.math("MULTIPLY", line, 0.22)))


def _fabric(g, axis, s):
    waves = []
    for direction in ("X", "Y", "Z"):
        w = g.nodes.new("ShaderNodeTexWave")
        w.wave_type, w.bands_direction = "BANDS", direction
        g.links.new(g.coords(), w.inputs["Vector"])
        w.inputs["Scale"].default_value = 260 * s
        waves.append(w.outputs[1])
    weave = g.math("MAXIMUM", g.math("MAXIMUM", waves[0], waves[1]), waves[2])
    fuzz = g.noise(g.coords(), 35 * s, 4)
    g.color(g.mix(g.ramp(g.math("ADD", g.math("MULTIPLY", weave, 0.5), g.math("MULTIPLY", fuzz, 0.5)), 0.25, 0.8),
                  _shade(g.base, 0.72), _shade(g.base, 1.08)))
    g.bump(weave, 0.35)
    g.roughness(0.9)


def _leather(g, axis, s):
    v = g.coords()
    dist, _ = g.voronoi(v, 260 * s)
    g.color(g.mix(g.ramp(g.noise(v, 9 * s, 4), 0.3, 0.7), _shade(g.base, 0.8), _shade(g.base, 1.25)))
    g.bump(dist, 0.3)
    g.roughness(g.math("ADD", 0.32, g.math("MULTIPLY", g.noise(v, 14 * s, 2), 0.2)))


def _chips(g, layers, seam, seam_col, rough, mottled=0.94):
    v = g.coords()
    col = g.mix(g.ramp(g.noise(v, 5, 4), 0.3, 0.7), _shade(g.base, mottled), _shade(g.base, 1.03))
    for scale, density, size, hexcol in layers:
        col = g.mix(g.specks(v, scale, density, size), col, _lin(hexcol))
    if seam:
        col = g.mix(g.seams(v, *seam), col, _lin(seam_col))
    g.color(col)
    g.roughness(g.math("ADD", rough, g.math("MULTIPLY", g.noise(v, 9, 3), 0.12)))
    return v


def _terrazzo(g, axis, s):
    _chips(g, [(70 * s, 0.26, 0.42, "#f6f1e4"), (95 * s, 0.2, 0.4, "#5a534b"), (150 * s, 0.22, 0.45, "#9a7b57"),
               (210 * s, 0.25, 0.45, "#2f2c29")], (0.4, 0.4, 0.003), "#5d574f", 0.14)


def _terrazzo_dark(g, axis, s):
    _chips(g, [(80 * s, 0.25, 0.42, "#d9d7d0"), (130 * s, 0.25, 0.45, "#1f2022"), (200 * s, 0.2, 0.45, "#8f9296")],
           (0.3, 0.3, 0.003), "#232426", 0.2)


def _granite_black(g, axis, s):
    _chips(g, [(450 * s, 0.14, 0.38, "#d5d5d2"), (900 * s, 0.25, 0.4, "#77787c"), (260 * s, 0.05, 0.3, "#a9c2d6")],
           None, None, 0.06, 0.8)


def _stone_white(g, axis, s):
    _chips(g, [(520 * s, 0.22, 0.4, "#a3a3a0"), (300 * s, 0.07, 0.35, "#5c5c5a"), (800 * s, 0.2, 0.4, "#ffffff")],
           None, None, 0.2)


def _ceiling_tile(g, axis, s):
    v = g.coords()
    pits = g.math("MAXIMUM", g.specks(v, 170 * s, 0.2, 0.3), g.specks(v, 70 * s, 0.1, 0.2))
    worm = g.math("MULTIPLY", g.specks(g.coords((1, 0.25, 1)), 110 * s, 0.08, 0.3), 1.0)
    pits = g.math("MAXIMUM", pits, worm)
    col = g.mix(g.ramp(g.noise(v, 30 * s, 3), 0.3, 0.7), _shade(g.base, 0.95), g.base)
    col = g.mix(pits, col, _lin("#5f5e59"))
    col = g.mix(g.seams(v, 0.6, 0.3, 0.004, 0.5), col, _lin("#b9b8b1"))
    g.color(col)
    g.bump(g.math("SUBTRACT", 1.0, pits), 0.5, 0.002)
    g.roughness(0.92)


def _vinyl(g, axis, s):
    check = g.nodes.new("ShaderNodeTexChecker")
    g.links.new(g.coords(), check.inputs["Vector"])
    check.inputs["Scale"].default_value = 1 / 0.45
    sx = g.noise(g.coords((1.5, 40, 1)), 6 * s, 3, 0.6)
    sy = g.noise(g.coords((40, 1.5, 1)), 6 * s, 3, 0.6)
    pick = g.nodes.new("ShaderNodeMix")
    g.links.new(check.outputs[1], pick.inputs[0])
    g.links.new(sx, pick.inputs[2])
    g.links.new(sy, pick.inputs[3])
    streak = pick.outputs[0]
    col = g.mix(g.ramp(streak, 0.3, 0.7), _shade(g.base, 0.8), _shade(g.base, 1.08))
    col = g.mix(g.specks(g.coords(), 300 * s, 0.15, 0.4), col, _shade(g.base, 0.6))
    col = g.mix(g.seams(g.coords(), 0.45, 0.45, 0.0025), col, _shade(g.base, 0.5))
    g.color(col)
    g.bump(streak, 0.03)
    g.roughness(g.math("ADD", 0.3, g.math("MULTIPLY", streak, 0.25)))


BUILDERS = {"paint": _paint, "plastic": _plastic, "wood": _wood, "brushed": _brushed, "fabric": _fabric,
            "leather": _leather, "terrazzo": _terrazzo, "terrazzo_dark": _terrazzo_dark,
            "granite_black": _granite_black, "stone_white": _stone_white, "ceiling_tile": _ceiling_tile,
            "vinyl": _vinyl}
PRESET_KIND = {"WOOD": "wood", "BRUSHED_METAL": "brushed", "FABRIC": "fabric", "PLASTIC": "plastic",
               "CERAMIC": "plastic", "RUBBER": "plastic"}


def _longest_axis(obj):
    if obj.type != "MESH" or not obj.data.vertices:
        return "Z"
    lo, hi = [1e9] * 3, [-1e9] * 3
    for vert in obj.data.vertices:
        for i in range(3):
            lo[i], hi[i] = min(lo[i], vert.co[i]), max(hi[i], vert.co[i])
    span = [hi[i] - lo[i] for i in range(3)]
    return "XYZ"[span.index(max(span))]


def tag(obj, kind, axis=None, scale=1.0):
    if kind not in BUILDERS:
        raise ValueError(f"Unknown texture kind {kind}")
    mats = obj.data.materials
    if not mats or mats[0] is None:
        return None
    src = mats[0]
    if src.get("tex"):
        src = bpy.data.materials.get(src.get("tex_src", ""), src)
    if axis is None:
        axis = _longest_axis(obj) if kind in {"wood", "brushed"} else "Z"
    key = (src.name, kind, axis, scale)
    mat = _cache.get(key)
    if mat is None:
        mat = src.copy()
        mat.name = f"{src.name}.{kind}" + (f".{axis}" if kind in {"wood", "brushed"} else "")
        BUILDERS[kind](G(mat), axis, scale)
        mat["tex"], mat["tex_src"] = kind, src.name
        _cache[key] = mat
    mats[0] = mat
    return mat


def auto(objects=None):
    """tag 되지 않은 메시 재질을 프리셋에 맞는 질감으로 바꾼다. 발광·투명 재질과 글자는 건너뛴다."""
    done = 0
    for obj in objects or bpy.context.scene.objects:
        if obj.type != "MESH" or not obj.data.materials or obj.data.materials[0] is None:
            continue
        mat = obj.data.materials[0]
        if mat.get("tex") or not mat.use_nodes:
            continue
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is None or bsdf.inputs["Emission Strength"].default_value > 0 or bsdf.inputs["Alpha"].default_value < 1:
            continue
        kind = PRESET_KIND.get(mat.get("excad_finish", "PLASTIC"), "plastic")
        if max(obj.dimensions) < 0.02 and kind == "plastic":
            continue
        tag(obj, kind)
        done += 1
    return done
