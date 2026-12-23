"""뷰어의 걷기 규칙(view3d.js)을 GLB 형상에 그대로 적용해, 참고 경로(ref/routes.json)를 따라 걸어지는지 검사한다.
사용: python walk_test.py <glb...>   (좌표는 Blender 식 z-up 으로 바꿔 계산)
"""
import sys, json, struct, heapq, math
import numpy as np

EYE, REACH, STEP_UP, RAYS, S = 1.55, 0.35, 0.24, (0.4, 0.9, 1.45), 2.45


def load(path):
    d = open(path, "rb").read()
    jl = struct.unpack_from("<I", d, 12)[0]
    js = json.loads(d[20:20 + jl]); blob = d[28 + jl:]
    def acc(i):
        a = js["accessors"][i]; v = js["bufferViews"][a["bufferView"]]
        off = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a["componentType"]]
        n = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[a["type"]]
        return np.frombuffer(blob, dt, a["count"] * n, off).reshape(-1, n)
    tris = []
    for node in js["nodes"]:
        if "mesh" not in node: continue
        t = np.array(node.get("translation", [0, 0, 0]), np.float32)
        for pr in js["meshes"][node["mesh"]]["primitives"]:
            mat = js["materials"][pr["material"]] if "material" in pr else {}
            p = acc(pr["attributes"]["POSITION"]) + t
            idx = acc(pr["indices"]).reshape(-1, 3) if "indices" in pr else np.arange(len(p)).reshape(-1, 3)
            tris.append(p[idx])
    T = np.concatenate(tris)                                   # (n, 3, 3) y-up
    return np.stack([T[..., 0], -T[..., 2], T[..., 1]], -1).astype(np.float64)   # → Blender x, y, z


T = np.concatenate([load(p) for p in sys.argv[1:]])
V0, E1, E2 = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
LO, HI = T.min(1), T.max(1)
print("triangles", len(T))


def ray(o, d, far):
    o = np.asarray(o, float); d = np.asarray(d, float)
    a, b = o, o + d * far
    m = np.all(np.minimum(a, b) - 1e-6 <= HI, 1) & np.all(np.maximum(a, b) + 1e-6 >= LO, 1)
    if not m.any(): return None
    v0, e1, e2 = V0[m], E1[m], E2[m]
    h = np.cross(d, e2); det = (e1 * h).sum(1)
    ok = np.abs(det) > 1e-12
    inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    s = o - v0; u = (s * h).sum(1) * inv
    q = np.cross(s, e1); v = (q @ d) * inv
    t = (e2 * q).sum(1) * inv
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6) & (t <= far)
    return float(t[hit].min()) if hit.any() else None


class Walker:
    def __init__(self, x, y, feet): self.x, self.y, self.feet = x, y, feet
    def blocked(self, dx, dy, reach):
        return any(ray((self.x, self.y, self.feet + h), (dx, dy, 0), reach) is not None for h in RAYS)
    def step(self, dx, dy, dt=1 / 30):
        if dx and not self.blocked(math.copysign(1, dx), 0, REACH + abs(dx)): self.x += dx
        if dy and not self.blocked(0, math.copysign(1, dy), REACH + abs(dy)): self.y += dy
        t = ray((self.x, self.y, self.feet + STEP_UP), (0, 0, -1), 4)
        if t is not None: self.feet += ((self.feet + STEP_UP - t) - self.feet) * min(1, dt * 14)
    def goto(self, tx, ty, speed=1.6, dt=1 / 30, limit=40.0):
        t = 0.0; best = 1e9; stall = 0
        while t < limit:
            dx, dy = tx - self.x, ty - self.y; dist = math.hypot(dx, dy)
            if dist < 0.25: return True
            k = speed * dt / dist
            self.step(dx * k, dy * k, dt); t += dt
            if dist < best - 1e-3: best, stall = dist, 0
            else:
                stall += 1
                if stall > 90: return False
        return False


RT = json.load(open("ref/routes.json", encoding="utf-8"))
P = lambda p: (p[0] * S, -p[2] * S, p[1] * S)
nodes = {n["id"]: n for n in RT["nodes"]}
adj = {}
for e in RT["edges"]:
    adj.setdefault(e["a"], []).append((e["b"], e, False)); adj.setdefault(e["b"], []).append((e["a"], e, True))


def path(a, b):
    D, pv, pq = {a: 0}, {}, [(0, a)]
    while pq:
        d, k = heapq.heappop(pq)
        if k == b: break
        if d > D.get(k, 1e9): continue
        for n, e, rev in adj.get(k, []):
            nd = d + e["metres"]
            if nd < D.get(n, 1e9): D[n] = nd; pv[n] = (k, e, rev); heapq.heappush(pq, (nd, n))
    pts, k = [], b
    while k in pv:
        k0, e, rev = pv[k]; seg = e["path"][::-1] if rev else e["path"]
        pts = [P(p) for p in seg] + pts; k = k0
    return pts


def run(a, b):
    pts = path(a, b)
    if not pts: print("NO PATH", a, b); return
    w = Walker(pts[0][0], pts[0][1], pts[0][2])
    for i, p in enumerate(pts[1:], 1):
        if not w.goto(p[0], p[1]):
            print(f"STUCK {nodes[a]['ko']} → {nodes[b]['ko']}: at ({w.x:.2f},{w.y:.2f},{w.feet:.2f}) heading to ({p[0]:.2f},{p[1]:.2f},{p[2]:.2f}) waypoint {i}/{len(pts)}")
            return
    print(f"OK    {nodes[a]['ko']} → {nodes[b]['ko']}: {len(pts)} waypoints, end feet {w.feet:.2f} (target {pts[-1][2]:.2f})")


if __name__ == "__main__":
    for a, b in (("MAIN_IN_1", "AV_ROOM_2"), ("MAIN_IN_1", "STAIR_1F"), ("MAIN_IN_1", "F2_CLASS_3_1_1"),
                 ("MAIN_IN_1", "F2_STUDY_2"), ("MAIN_IN_1", "F3_TASK_C"), ("MAIN_IN_1", "F3_FUSION_C_2"),
                 ("F2_CLASS_3_4_2", "F3_CAMERA")):
        run(a, b)


def run_edge(a, b):
    e = next(e for e in RT["edges"] if (e["a"], e["b"]) == (a, b))
    pts = [P(p) for p in e["path"]]
    w = Walker(pts[0][0], pts[0][1] - 0.5, P(nodes[a]["pos"])[2])
    for i, p in enumerate(pts):
        ok = w.goto(p[0], p[1])
        print(f"  {i} {'ok ' if ok else 'STUCK'} at ({w.x:.2f},{w.y:.2f},{w.feet:.2f}) want z {p[2]:.2f}")
        if not ok: break
