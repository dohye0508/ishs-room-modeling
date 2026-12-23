# 구워진 공간(out_3d_spaces/*.glb)과 미리보기 렌더를 뷰어 자산으로 옮기고 viewer/spaces.js 를 쓴다.
import subprocess, sys, cv2, json, re, shutil
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).parent
ORDER = [("auditorium", "강당"), ("corridor1f", "1층 복도"), ("stairwell", "계단실"), ("corridor2f", "2층 복도"),
         ("classroom", "교실"), ("studyhall", "자습실"), ("corridor3f", "3층 복도"), ("lecture3f", "3층 강의실"),
         ("seminar3f", "3층 세미나실")]
assets = ROOT / "viewer" / "assets"
(assets / "3d").mkdir(parents=True, exist_ok=True)
(assets / "scene").mkdir(parents=True, exist_ok=True)
out = []
for sid, name in ORDER:
    glb = ROOT / "out_3d_spaces" / f"{sid}.glb"
    src = ROOT / "spaces" / f"{sid}.py"
    if not glb.exists() or not src.exists():
        continue
    out_glb = assets / "3d" / f"space_{sid}.glb"
    if not out_glb.exists() or out_glb.stat().st_mtime < glb.stat().st_mtime:
        # 굽기 때 노이즈 제거를 못 하므로(메모리) 텍스처에서 지운다
        subprocess.run([sys.executable, str(ROOT / "denoise_glb.py"), str(glb), str(out_glb), "16", "0.5"], check=True)
    m = re.search(r"^START\s*=\s*\(([^)]*)\)", src.read_text(encoding="utf-8"), re.M)
    start = [float(v) for v in m.group(1).split(",")[:4]] if m else None
    renders = []
    pngs = sorted((ROOT / "out_spaces" / sid).glob("Cam_*.png"), key=lambda p: ("Overview" not in p.name, p.name))
    for png in pngs:
        dst = assets / "scene" / f"{sid}_{png.stem}.jpg"
        if not dst.exists() or dst.stat().st_mtime < png.stat().st_mtime:
            im = cv2.fastNlMeansDenoisingColored(cv2.imread(str(png)), None, 10, 10, 5, 15)
            Image.fromarray(im[:, :, ::-1]).save(dst, quality=88)
        renders.append({"name": png.stem, "src": f"assets/scene/{dst.name}"})
    poster = next((r["src"] for r in renders if "Overview" not in r["name"]), renders[0]["src"] if renders else None)
    out.append({"id": sid, "name": name, "glb": f"assets/3d/space_{sid}.glb", "poster": poster, "renders": renders,
                "start": start})


# ---- 건물 전체: 참고 평면으로 만든 한 건물(build_building.py)을 구역별 GLB 로 싣는다. 로비가 있는 1층이 먼저
parts, shots = [], []
lob_src, lob_dst = ROOT / "out_3d" / "lobby.glb", assets / "3d" / "lobby.glb"      # 로비도 텍스처를 절반으로
if lob_src.exists() and (not lob_dst.exists() or lob_dst.stat().st_size > 0.6 * lob_src.stat().st_size):
    subprocess.run([sys.executable, str(ROOT / "denoise_glb.py"), str(lob_src), str(lob_dst), "0", "0.5"], check=True)
for zone in ("F1", "AV", "ST", "F2", "F3"):
    glb = ROOT / "out_3d_building" / f"building_{zone}.glb"
    if not glb.exists():
        continue
    dst = assets / "3d" / f"building_{zone}.glb"
    if not dst.exists() or dst.stat().st_mtime < glb.stat().st_mtime:
        subprocess.run([sys.executable, str(ROOT / "denoise_glb.py"), str(glb), str(dst), "16", "0.5"], check=True)
    parts.append({"id": zone, "url": f"assets/3d/{dst.name}", "rot": 0, "t": [0, 0, 0]})
# 방 안 가구: 따로 만든 공간에서 가구만 구운 GLB(out_3d_furn)를 평면의 방 자리에 놓는다 (회전°, x, y, z)
S = 2.45
F2 = 1.71 * S
ROOMS_2F = [(-1.97, 1.68), (1.68, 5.17), (5.17, 8.70), (8.70, 12.41)]          # 3-1 ~ 3-4 의 x 범위(참고 단위)
FURN = [("classroom", 180, x1 * S - 0.1, 11.8, F2, [((x1 - x0) * S - 0.2) / 9.0, 1, 1]) for x0, x1 in ROOMS_2F]
FURN += [("studyhall", 0, 5.21 * S + 0.1, 0.56 * S - 9.08, F2, None)]                       # 큰 자습실
if parts:
    for sid, rot, tx, ty, tz, sc in FURN:
        glb = ROOT / "out_3d_furn" / f"{sid}.glb"
        if not glb.exists():
            continue
        dst = assets / "3d" / f"furn_{sid}.glb"
        if not dst.exists() or dst.stat().st_mtime < glb.stat().st_mtime:
            subprocess.run([sys.executable, str(ROOT / "denoise_glb.py"), str(glb), str(dst), "16", "0.5"], check=True)
        parts.append({"id": "furn_" + sid, "url": f"assets/3d/{dst.name}", "rot": rot, "t": [round(tx, 3), round(ty, 3), round(tz, 3)], **({"s": [round(v, 4) for v in sc]} if sc else {})})
for png in sorted((ROOT / "out_building").glob("Cam_*.png")):
    dst = assets / "scene" / f"building_{png.stem}.jpg"
    if not dst.exists() or dst.stat().st_mtime < png.stat().st_mtime:
        im = cv2.fastNlMeansDenoisingColored(cv2.imread(str(png)), None, 10, 10, 5, 15)
        Image.fromarray(im[:, :, ::-1]).save(dst, quality=88)
    shots.append({"name": png.stem, "src": f"assets/scene/{dst.name}"})
# 문짝: 뷰어가 다가가면 열리는 문으로 그린다(굽지 않음). 닫아 둔 문(엘리베이터·설비실·바깥문)은 건물 쪽에 구워져 있다
doors = []
ref = ROOT / "ref" / "boxes.json"
if parts and ref.exists():
    for b in json.loads(ref.read_text(encoding="utf-8")):
        n = b["name"].upper()
        if b["kind"] != "door" or b.get("exit") or b.get("locked") or any(k in n for k in ("ELEVATOR", "EPS", "SHAFT", "STORE")):
            continue
        B = b["box"]
        along_y = (B[1] - B[0]) < (B[5] - B[4])             # 참고 z 방향으로 뻗은 문 = Blender y 방향
        w = (B[5] - B[4] if along_y else B[1] - B[0]) * S
        doors.append({"c": [round((B[0] + B[1]) / 2 * S, 3), round(-(B[4] + B[5]) / 2 * S, 3), round(B[2] * S, 3)],
                      "w": round(w, 3), "h": round((B[3] - B[2]) * S, 3), "along": "y" if along_y else "x",
                      "kind": "padded" if "AV_ROOM" in n else "glass" if ("유리" in b.get("ko", "") or "MAIN" in n) else
                              "dark" if str(b["floor"]) in ("1", "AV", "stair") else "wood"})
bld = {"parts": parts, "extras": [], "start": [2.45, 2.45, -90], "renders": shots, "doors": doors,
       "poster": shots[0]["src"] if shots else None} if parts else None
print("spaces:", [s["id"] for s in out], "| building parts:", [p["id"] for p in parts])

(ROOT / "viewer" / "spaces.js").write_text("// Generated by make_spaces.py. Do not edit by hand.\nwindow.VIEWER_SPACES = "
                                           + json.dumps(out, ensure_ascii=False, indent=1) + ";\nwindow.VIEWER_BUILDING = " + json.dumps(bld) + ";\n", encoding="utf-8")
