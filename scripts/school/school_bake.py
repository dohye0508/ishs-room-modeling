# 합친 건물을 뷰어용으로 내보낸다. 무늬(UV0, 반복 텍스처)와 조명(UV1, 구역별 한 장)을 따로 저장해 얼룩이 생기지 않는다.
# 사용: blender -b out_school/school.blend --python school_bake.py -- <out_school> <해상도> <샘플> <구역,구역|all> [nobake]
# 결과: out_school/<구역>.glb, <구역>.npy (빛의 양, 선형), <구역>_mask.npy
import json
import math
import os
import struct
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

A = sys.argv[sys.argv.index("--") + 1:]
OUT, RES, SPP = Path(__file__).parent / A[0], int(A[1]), int(A[2])
NOBAKE, PROBE = "nobake" in A[4:], "probe" in A[4:]      # probe: 안 보이거나 빛이 전혀 안 닿는 면을 찾아 keep.npy 로 저장
PAT = json.loads((Path(__file__).parent / "viewer/assets/tex/patterns.json").read_text(encoding="utf-8"))
DATA = json.loads((OUT / "school.json").read_text(encoding="utf-8"))
UNLIT = {"emit", "glass", "clear"}
FIT = {"img", "paper", "poster"}                  # 판 하나에 그림 한 장이 꽉 차는 종류
T0 = time.time()
dg = bpy.context.evaluated_depsgraph_get()


def split(name):
    p = name.split("|")
    return p[0], (p[1] if len(p) > 1 else "ffffff"), (p[2] if len(p) > 2 else None)


def zone_of(o):
    leaf = None
    while o is not None:
        if leaf is None and "leaf" in o:
            leaf = o["leaf"]
        if "zone" in o:
            return o["zone"], leaf
        o = o.parent
    return None, leaf


# ---- 1. 모든 부품을 세계 좌표 다각형으로
class Obj:
    pass


objs = []
for ob in bpy.data.objects:
    if ob.type not in ("MESH", "CURVE", "FONT"):
        continue
    z, leaf = zone_of(ob)
    if z is None:
        continue
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    if not me.polygons:
        ev.to_mesh_clear(); continue
    M = np.array(ob.matrix_world)
    co = np.empty(len(me.vertices) * 3, np.float64); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    o = Obj()
    o.zone, o.leaf, o.mat, o.name = z, leaf, (ob.material_slots[0].material.name if ob.material_slots else "plain|ffffff"), ob.name
    o.local = co * np.linalg.norm(M[:3, :3], axis=0)
    o.co = co @ M[:3, :3].T + M[:3, 3]
    r = np.abs(M[:3, :3] / np.linalg.norm(M[:3, :3], axis=0))
    o.axis = bool(np.all((r < 1e-3) | (r > .999)))
    o.polys = [list(p.vertices) for p in me.polygons]
    me.calc_loop_triangles()
    o.tris = [[] for _ in o.polys]
    for t in me.loop_triangles:
        o.tris[t.polygon_index].append(tuple(t.vertices))
    ev.to_mesh_clear()
    objs.append(o)
print("OBJ", len(objs), "polys", sum(len(o.polys) for o in objs), round(time.time() - T0, 1), flush=True)

# ---- 2. 어디서도 안 보이는 면 버리기
V, F, base = [], [], 0
for o in objs:
    if split(o.mat)[0] == "clear":
        continue
    V.append(o.co)
    F += [(a + base, b + base, c + base) for ts in o.tris for a, b, c in ts]
    base += len(o.co)
V = np.concatenate(V)
tree = BVHTree.FromPolygons(V.tolist(), F, all_triangles=True)
P = np.array(DATA["probes"])
rng = np.random.default_rng(1)


def visible(pts, n):
    for p in pts:
        q = p + n * .006
        d = P - q
        side = d @ n
        ok = np.nonzero(side > .02)[0]
        if not len(ok):
            continue
        dist = np.linalg.norm(d[ok], axis=1)
        order = ok[np.argsort(dist)]
        pick = np.concatenate([order[:10], order[10:60:5], order[60::max(1, len(order) // 14)]])
        qv = Vector(q)
        for i in pick:
            v = Vector(P[i] - q); L = v.length
            if tree.ray_cast(qv, v / L, L)[0] is None:
                return True
    return False


kept = total = 0
PART = os.environ.get("PART")                      # "i/n": 보이는 면 찾기만 n 갈래로 나눠 한다
if PART:
    PI, PN = map(int, PART.split("/")); vis = np.zeros(sum(len(o.polys) for o in objs), bool)
KEEP = None if PART else np.logical_or.reduce([np.load(f) for f in sorted(OUT.glob("vis_*.npy"))]) if PROBE else np.load(OUT / "keep.npy")
for o in objs:
    o.faces = []                                   # (삼각형들, 법선, 넓이, 정점 번호)
    for poly, ts in zip(o.polys, o.tris):
        c = o.co[np.array(ts)]
        cr = np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0])
        ar = np.linalg.norm(cr, axis=1)
        s = ar.sum()
        total += 1
        if s < 1e-9 or (KEEP is not None and not KEEP[total - 1]) or (PART and total % PN != PI):
            continue
        n = cr.sum(0) / np.linalg.norm(cr.sum(0))
        if o.leaf is None and KEEP is None:
            big = np.argsort(-ar)[:4]
            pts = [c[i].mean(0) for i in big]
            if s > .02:
                for i in big[:3]:
                    for w in ((.8, .1, .1), (.1, .8, .1), (.1, .1, .8), (.94, .03, .03), (.03, .94, .03), (.03, .03, .94), (.48, .48, .04), (.04, .48, .48)):
                        pts.append(w[0] * c[i][0] + w[1] * c[i][1] + w[2] * c[i][2])
            if not visible(pts, n):
                continue
        if PART:
            vis[total - 1] = True
        o.faces.append((ts, n, s / 2, poly, total - 1)); kept += 1
print("VISIBLE", kept, "/", total, round(time.time() - T0, 1), flush=True)

if PART:
    np.save(OUT / f"vis_{PI}.npy", vis)
    sys.exit(0)

# ---- 3. 섬(이어진 비슷한 방향의 면)으로 묶어 조명 자리 배치
zones = sorted({o.zone for o in objs}) if A[3] == "all" else A[3].split(",")
hinge = {lf["node"]: (d, lf) for d in DATA["doors"] for lf in d["leaves"]}


class Island:
    __slots__ = ("o", "faces", "u", "v", "o0", "w", "h", "px", "py", "x", "y", "c")


def islands(o):
    kind = split(o.mat)[0]
    if kind in UNLIT or (kind == "img" and split(o.mat)[1] == "exit"):
        return []
    edge = {}
    for i, f in enumerate(o.faces):
        vs = f[3]
        for a, b in zip(vs, vs[1:] + vs[:1]):
            edge.setdefault((min(a, b), max(a, b)), []).append(i)
    nb = [[] for _ in o.faces]
    for fs in edge.values():
        for a in fs:
            nb[a] += [b for b in fs if b != a]
    done, out = [False] * len(o.faces), []
    for seed in np.argsort([-f[2] for f in o.faces]):
        if done[seed]:
            continue
        n0, todo, grp = o.faces[seed][1], [seed], []
        done[seed] = True
        while todo:
            i = todo.pop(); grp.append(i)
            for j in nb[i]:
                if not done[j] and o.faces[j][1] @ n0 > .80:
                    done[j] = True; todo.append(j)
        best, e = 0, None                          # 가장 긴 모서리를 가로로
        for i in grp[:40]:
            vs = o.faces[i][3]
            for a, b in zip(vs, vs[1:] + vs[:1]):
                d = o.co[b] - o.co[a]; L = d @ d
                if L > best:
                    best, e = L, d
        u = e - n0 * (e @ n0); u /= np.linalg.norm(u)
        s = Island(); s.o, s.faces, s.u, s.v = o, grp, u, np.cross(n0, u)
        ids = np.unique(np.concatenate([np.array(o.faces[i][3]) for i in grp]))
        pu, pv = o.co[ids] @ s.u, o.co[ids] @ s.v
        s.o0 = (pu.min(), pv.min()); s.w, s.h = np.ptp(pu), np.ptp(pv)
        if s.h > s.w:                              # 눕혀서 채우기 쉽게
            s.u, s.v = s.v, -s.u
            pu, pv = o.co[ids] @ s.u, o.co[ids] @ s.v
            s.o0 = (pu.min(), pv.min()); s.w, s.h = np.ptp(pu), np.ptp(pv)
        s.c = None
        out.append(s)
    if o.leaf:                                     # 문짝 옆면은 앞면의 밝기를 빌려 쓴다
        d, lf = hinge[o.leaf]
        ax = np.array([1., 0, 0]) if d["along"] == "x" else np.array([0, 1., 0])
        front = [s for s in out if abs(np.cross(s.u, s.v) @ ax) < .5 and abs(np.cross(s.u, s.v)[2]) < .5]
        if front:
            for s in out:
                if s not in front:
                    s.c = front[0]
    return out


PAD = 2


def pack(isl, res):
    """큰 것부터, 바닥선이 가장 낮은 자리에 놓는다"""
    todo = [s for s in isl if s.c is None]
    area = sum(s.w * s.h for s in todo)
    d = math.sqrt(res * res * .97 / max(area, .1))
    while d > 1:
        for s in isl:
            s.px, s.py = max(1, round(s.w * d)), max(1, round(s.h * d))
        sky, ok = np.full(res - PAD, PAD, np.int32), max(s.px for s in todo) + 2 * PAD <= res
        if ok:
            for s in sorted(todo, key=lambda s: (-s.py, -s.px)):
                w = s.px + 2 * PAD if s.px + 2 * PAD <= len(sky) else s.px
                top = np.lib.stride_tricks.sliding_window_view(sky, w).max(1)
                x = int(np.argmin(top)); y = int(top[x])
                if y + s.py + PAD > res:
                    ok = False; break
                s.x, s.y = x + PAD, y
                sky[x:x + w] = y + s.py + 2 * PAD
        if ok:
            return d, sum(s.px * s.py for s in todo) / res / res
        d *= .97
    raise RuntimeError("pack failed")


# ---- 4. 무늬 좌표(UV0)
def uv0(o, ts, n, rnd):
    kind, hexc, _ = split(o.mat)
    ids = np.array(ts).ravel()
    p = o.co[ids]
    if kind in FIT:
        up = np.array([0, 0, 1.]); r = np.cross(up, n)
        if np.linalg.norm(r) < .3:
            return np.zeros((len(ids), 2))
        r /= np.linalg.norm(r)
        a = o.co @ r
        z = o.co[:, 2]
        return np.stack([(p @ r - a.min()) / max(np.ptp(a), 1e-6), 1 - (p[:, 2] - z.min()) / max(np.ptp(z), 1e-6)], 1)
    q, m, all_ = p, n, o.co
    if not o.axis:                                 # 돌려 놓은 가구는 자기 좌표에서 펼친다
        q, all_ = o.local[ids], o.local
        tri = q[:3]; m = np.cross(tri[1] - tri[0], tri[2] - tri[0])
    k = int(np.argmax(np.abs(m)))
    iu, iv = [(1, 2), (0, 2), (0, 1)][k]
    if kind in ("wood", "metal"):
        L = np.ptp(all_, axis=0)
        if L[iv] > L[iu]:
            iu, iv = iv, iu
        off = rnd
    elif kind == "floor" or kind == "dark":
        off = (-1.95, 1.5)
    elif kind == "tactile":
        off = (-all_[:, iu].min(), -all_[:, iv].min())
    else:
        off = (0, 0)
    s = PAT[kind]["size"] if kind in PAT and "size" in PAT[kind] else 1.0
    return np.stack([(q[:, iu] + off[0]) / s, -(q[:, iv] + off[1]) / s], 1)


def group(name):
    kind, hexc, val = split(name)
    return f"{kind}|{hexc}" if kind == "img" else f"{kind}|{val}" if kind in ("emit", "clear") else kind


def tint(name):
    kind, hexc, _ = split(name)
    if kind == "img" or (kind in PAT and PAT[kind].get("colored")):
        return (1., 1., 1.)
    return tuple(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in (int(hexc[i:i + 2], 16) / 255 for i in (0, 2, 4)))


def glb(path, nodes):
    """nodes = [(이름, 위치, {재질: (pos, uv0, uv1, idx)})]. 좌표는 three.js 축(x, z, -y)."""
    js = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [], "materials": [],
          "accessors": [], "bufferViews": [], "buffers": [{}]}
    blob, mats = bytearray(), {}

    def acc(arr, ct, typ, target, norm=False, mm=False):
        while len(blob) % 4:
            blob.append(0)
        js["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": arr.nbytes, "target": target})
        a = {"bufferView": len(js["bufferViews"]) - 1, "componentType": ct, "count": len(arr), "type": typ}
        if norm:
            a["normalized"] = True
        if mm:
            a["min"], a["max"] = arr.min(0).tolist(), arr.max(0).tolist()
        js["accessors"].append(a); blob.extend(arr.tobytes())
        return len(js["accessors"]) - 1
    tri = 0
    for name, loc, prims in nodes:
        pr = []
        for m, (pos, nrm, t0, t1, rgb, idx) in sorted(prims.items()):
            if m not in mats:
                mats[m] = len(mats); js["materials"].append({"name": m})
            at = {"POSITION": acc(pos.astype("<f4"), 5126, "VEC3", 34962, mm=True),
                  "TEXCOORD_0": acc(t0.astype("<f4"), 5126, "VEC2", 34962),
                  "COLOR_0": acc(np.round(np.concatenate([rgb, np.ones((len(rgb), 1))], 1) * 65535).astype("<u2"), 5123, "VEC4", 34962, True),
                  "TEXCOORD_1": acc(np.round(np.clip(t1, 0, 1) * 65535).astype("<u2"), 5123, "VEC2", 34962, True)}
            if split(m)[0] in ("glass", "metal", "granite", "floor", "dark", "stair", "stone", "clear"):
                at["NORMAL"] = acc(nrm.astype("<f4"), 5126, "VEC3", 34962)
            big = len(pos) > 65535
            pr.append({"attributes": at, "material": mats[m],
                       "indices": acc(idx.astype("<u4" if big else "<u2"), 5125 if big else 5123, "SCALAR", 34963)})
            tri += len(idx) // 3
        js["meshes"].append({"primitives": pr})
        js["nodes"].append({"name": name, "mesh": len(js["meshes"]) - 1, "translation": [loc[0], loc[2], -loc[1]]})
        js["scenes"][0]["nodes"].append(len(js["nodes"]) - 1)
    while len(blob) % 4:
        blob.append(0)
    js["buffers"][0]["byteLength"] = len(blob)
    j = json.dumps(js, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(j) + len(blob)))
        f.write(struct.pack("<II", len(j), 0x4E4F534A)); f.write(j)
        f.write(struct.pack("<II", len(blob), 0x004E4942)); f.write(blob)
    return tri, len(js["materials"]), path.stat().st_size // 1024


# ---- 5. 구역마다: 배치 -> GLB -> 조명 계산용 메시
bake = []
allz = sorted({o.zone for o in objs})
for z in allz:
    zo = [o for o in objs if o.zone == z and o.faces]
    isl = [s for o in zo for s in islands(o)]
    dens, fill = pack(isl, RES)
    of = {}                                        # (객체, 면) -> 섬
    for s in isl:
        for i in s.faces:
            of[(id(s.o), i)] = s
    nodes, lit, unl = {}, ([], [], []), ([], [])
    for o in zo:
        rnd = rng.uniform(0, 1, 2)
        loc = tuple(hinge[o.leaf][1]["hinge"]) if o.leaf else (0, 0, 0)
        key = o.leaf or "static"
        bag = nodes.setdefault(key, (loc, {}))[1].setdefault(group(o.mat), [[], [], [], [], []])
        unlit = split(o.mat)[0] in UNLIT or o.mat.startswith("img|exit")
        for i, (ts, n, ar, poly, _) in enumerate(o.faces):
            ids = np.array(ts).ravel()
            p = o.co[ids]
            s = of.get((id(o), i))
            if s is None:
                t1 = np.zeros((len(ids), 2))
            elif s.c is not None:
                c = s.c
                t1 = np.tile([(c.x + c.px / 2) / RES, (c.y + c.py / 2) / RES], (len(ids), 1))
            else:
                fu = (p @ s.u - s.o0[0]) / max(s.w, 1e-9); fv = (p @ s.v - s.o0[1]) / max(s.h, 1e-9)
                t1 = np.stack([(s.x + np.clip(fu, 0, 1) * s.px) / RES, (s.y + np.clip(fv, 0, 1) * s.py) / RES], 1)
            bag[0].append(p - loc); bag[1].append(np.tile(n, (len(ids), 1))); bag[2].append(uv0(o, ts, n, rnd)); bag[3].append(t1); bag[4].append(np.tile(tint(o.mat), (len(ids), 1)))
            if s is not None and s.c is None:
                lit[0].append(p); lit[1].append(t1); lit[2].append((o.mat, len(ts)))
            else:
                unl[0].append(p); unl[1].append((o.mat, len(ts)))
    if z in zones and not PROBE:
        out = []
        for name, (loc, prims) in nodes.items():
            pp = {}
            for m, b in prims.items():
                a = [np.concatenate(v) for v in b]
                a[0] = np.stack([a[0][:, 0], a[0][:, 2], -a[0][:, 1]], 1); a[1] = np.stack([a[1][:, 0], a[1][:, 2], -a[1][:, 1]], 1)
                keyarr = np.round(np.concatenate([a[0] * 1e4, a[1] * 50, a[2] * 1e4, a[3] * 65535, a[4] * 4096], 1)).astype(np.int64)
                _, first, inv = np.unique(keyarr, axis=0, return_index=True, return_inverse=True)
                pp[m] = tuple(v[first] for v in a) + (inv.ravel(),)
            out.append((name, loc, pp))
        r = glb(OUT / f"{z}.glb", out)
        print("ZONE", z, "islands", len(isl), "px/m", round(dens, 1), "fill", round(fill, 2), "tris", r[0], "mats", r[1], "KB", r[2],
              round(time.time() - T0, 1), flush=True)
    bake.append((z, lit, unl, isl))
if NOBAKE:
    sys.exit(0)

# ---- 6. 계산용 장면: 조명은 그대로, 물체는 보이는 면만
for ob in list(bpy.data.objects):
    if ob.type != "LIGHT":
        bpy.data.objects.remove(ob, do_unlink=True)
mats = {}


def flat(name):
    """무늬 없이 평균색만 가진 확산 재질"""
    if name in mats:
        return mats[name]
    kind, hexc, val = split(name)
    m = bpy.data.materials.new("bk"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    if kind == "img" or (kind in PAT and PAT[kind].get("colored")):
        c = PAT[hexc if kind == "img" else kind]["mean"]
    else:
        c = [(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in (int(hexc[i:i + 2], 16) / 255 for i in (0, 2, 4))]
    em = float(val or 1) if kind == "emit" else (2.0 if name.startswith("img|exit") else 0)
    if em == 3.0:
        em = 0                                     # LED 판은 면광원이 대신한다
    if em:
        s = nt.nodes.new("ShaderNodeEmission"); s.inputs[0].default_value = (*c, 1); s.inputs[1].default_value = em
    else:
        s = nt.nodes.new("ShaderNodeBsdfDiffuse"); s.inputs[0].default_value = (*c, 1)
    nt.links.new(s.outputs[0], o.inputs[0])
    mats[name] = m
    return m


def mesh(name, pts, info, uv=None):
    co = np.concatenate(pts); n = len(co)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n); me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.loops.add(n); me.loops.foreach_set("vertex_index", np.arange(n, dtype=np.int32))
    me.polygons.add(n // 3); me.polygons.foreach_set("loop_start", np.arange(0, n, 3, dtype=np.int32))
    slots, mi = {}, []
    for m, k in info:
        if m not in slots:
            slots[m] = len(slots); me.materials.append(flat(m))
        mi += [slots[m]] * k
    me.polygons.foreach_set("material_index", np.array(mi, np.int32))
    if uv is not None:
        l = me.uv_layers.new(name="lm"); l.data.foreach_set("uv", np.concatenate(uv).astype(np.float32).ravel())
    me.update(calc_edges=True)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    return ob


obs = {}
for z, lit, unl, _ in bake:
    obs[z] = mesh("lit_" + z, lit[0], lit[2], lit[1])
    solid = [(p, i) for p, i in zip(*unl) if split(i[0])[0] != "clear"]
    if solid:
        mesh("unlit_" + z, [p for p, _ in solid], [i for _, i in solid])
sc = bpy.context.scene
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
try:
    pr.compute_device_type = "CUDA"; pr.get_devices()
    for d in pr.devices:
        d.use = d.type == "CUDA"
    sc.cycles.device = "GPU"
except Exception as e:                              # noqa: BLE001
    print("GPU 없음, CPU 로 계산", e)
sc.cycles.samples, sc.cycles.use_adaptive_sampling = SPP, False
sc.cycles.max_bounces = sc.cycles.diffuse_bounces = 5
sc.cycles.sample_clamp_indirect = 6
bk = sc.render.bake
bk.use_pass_direct = bk.use_pass_indirect = True; bk.use_pass_color = False
bk.margin, bk.margin_type, bk.use_clear = 3, "EXTEND", True
alive = np.zeros(total, bool)
for o in objs:
    for f in o.faces:
        alive[f[4]] = True
for z in zones:
    t = time.time()
    img = bpy.data.images.new("lm_" + z, RES, RES, float_buffer=True, alpha=True)
    img.generated_color = (0, 0, 0, 0)
    ob = obs[z]
    for sl in ob.material_slots:
        nt = sl.material.node_tree
        nd = nt.nodes.get("LM") or nt.nodes.new("ShaderNodeTexImage"); nd.name = "LM"; nd.image = img
        nt.nodes.active = nd
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"DIRECT", "INDIRECT"})
    a = np.empty(RES * RES * 4, np.float32); img.pixels.foreach_get(a)
    a = a.reshape(RES, RES, 4)
    if PROBE:                                      # 섬 전체가 새까맣다 = 벽 속이나 슬래브 겉면
        L = a[..., :3].max(2)
        for s in next(b[3] for b in bake if b[0] == z):
            if s.c is not None or s.o.leaf or s.px * s.py < 12:
                continue
            w = L[s.y:s.y + s.py, s.x:s.x + s.px]
            frac = float((w > 2e-3).mean())
            if s.w * s.h > .8 and frac < .25:
                print("DARK", z, s.o.name, s.o.mat, "size", round(s.w, 2), round(s.h, 2), "lit", round(frac, 3))
            if w.max() < 2e-3 or (s.w * s.h > .3 and frac < .012):
                for i in s.faces:
                    alive[s.o.faces[i][4]] = False
    else:
        np.save(OUT / f"{z}.npy", a.astype(np.float16))
    bpy.data.images.remove(img)
    print("BAKED", z, "sec", round(time.time() - t, 1), flush=True)
if PROBE:
    np.save(OUT / "keep.npy", alive)
    print("KEEP", int(alive.sum()), "/", total)
