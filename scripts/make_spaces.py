# 구워진 공간(out_3d_spaces/*.glb)과 미리보기 렌더를 뷰어 자산으로 옮기고 viewer/spaces.js 를 쓴다.
import os, subprocess, sys, cv2, json, re, shutil
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).parent
ORDER = [("classroom", "교실"), ("studyhall", "자습실"), ("corridor3f", "3층 복도"), ("lecture3f", "3층 강의실"), ("seminar3f", "3층 세미나실")]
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


# ---- 합친 건물: 로비·강당·1층 복도·계단·2층 복도가 이어진 한 모델(export_school.py 가 자산을 만든다). 아래는 그 안의 자리
SPOTS = [("lobby", "로비", [2.6, -3.9, 0, -62]), ("aud", "강당", [12.7, 2.1, 0, -100]), ("corridor1f", "1층 복도", [-1.2, -1.35, 0, 90]),
         ("stairs", "계단", [-14.9, -1.9, 0, 0]), ("corridor2f", "2층 복도", [-6.4, -1.35, 4.2, -90]),
         ("classroom", "교실", [15.5, -3.7, 4.2, 118]), ("study", "자습실", [17.2, .95, 4.2, -52])]
def main(x, y, z, a): return [round(x - 71.71, 2), round(y + 23.55, 2), round(z + 7.81, 2), a]      # noqa: E704  본관 좌표 -> 한 공간
if (ROOT / "viewer" / "assets" / "main" / "school.json").exists():
    SPOTS += [("mhall", "본관 중앙 홀", main(0, 7.6, 0, 180)), ("mlib", "본관 1층 로비", main(27.6, -5.2, 0, 8)), ("m1f", "본관 1층 복도", main(21, 7.1, 0, 90)), ("cafe", "북카페", main(-21.2, -4.6, 0, -40)), ("history", "역사관", main(21.6, -4.4, 0, 60)),
              ("imagine", "무한상상실", main(-15, -14.5, 0, -50)), ("m2f", "본관 2층", main(-24, 7.1, 3.6, -90)), ("m3f", "본관 3층", main(16.5, 7.1, 7.2, 90)), ("m4f", "입지관", main(-23.5, 11.4, 10.8, -90)), ("bridge", "구름다리", main(-29.3, 7.0, 3.6, 90)), ("walkway", "지붕길", main(28.9, -10.2, 0, 180))]
    if (ROOT / "viewer/assets/main/m3inf.glb").exists(): SPOTS += [("studio3", "본관 스튜디오", main(9.6, -9.5, 7.5, -160)), ("club3", "본관 동아리실", main(1.99, -8.9, 7.5, -146)), ("group3", "본관 그룹토의실", main(-.6, -9.35, 7.5, 140)), ("comp3", "본관 정보실", main(13.45, -15.1, 7.5, -45))]
    SPOTS.insert(5, ("corridor3f", "3층 복도", [-7.5, -1.0, 7.8, -88]))
if (ROOT / "viewer" / "assets" / "lab" / "school.json").exists():
    SPOTS += [("lab3f", "창의동 3층 복도", main(-8.5, -39.0, 10.13, -90)), ("lab2f", "창의동 2층 복도", main(4, -39.0, 6.77, -90)), ("physics", "창의동 물리 세미나실", main(-3.2, -36.4, 6.77, 60)), ("labhall", "창의동 승강기 앞", main(-11.4, -39.2, 6.77, 30)), ("pilotis", "창의동 필로티", main(5.5, -38.8, 0, 90))]
if (ROOT / "viewer" / "assets" / "lab1" / "school.json").exists():
    SPOTS += [("lab1f", "창의동 1층 복도", main(9.5, -39.0, 3.39, 90)), ("chem", "창의동 화학실험실", main(20.5, -36.6, 3.39, -50)), ("instr", "창의동 심화화학기기실", main(-2.9, -36.8, 3.39, 60))]
SKIP = os.environ.get("SKIP", "").split(","); SPOTS = [q for q in SPOTS if q[0] not in SKIP]                  # 아직 못 올리는 자리
if "posters" in sys.argv:                                     # 대표 사진: 서버(8778)를 켜 두고 python make_spaces.py posters [이름,이름]
    pick = [q for q in SPOTS if len(sys.argv) < 3 or q[0] in sys.argv[2].split(",")]
    jobs = [f"poster_{i}|=|1280x720|250|(w.place({a[0]},{a[1]},{a[2]},{a[3]},0), w.simulate({{}}, .05), w.render(), document.querySelectorAll('.hint').forEach((e) => (e.style.visibility = 'hidden')))" for i, _, a in pick]
    subprocess.run(["node", "selftest/cdp.mjs", "out_school/shots", "_load|http://127.0.0.1:8778/selftest/school.html?hold=1|1280x720|60000", *jobs], cwd=ROOT, check=True); sys.exit(0)
lobby = json.loads((ROOT / "viewer" / "data.js").read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";")).get("lobby", {})
spots = []
for sid, name, at in SPOTS:
    e = {"id": sid, "name": name.replace("본관 ", "").replace("창의동 ", ""), "at": at, "group": "창의동" if name.startswith("창의동") else "본관" if at[0] < -30 else "자주동"}
    shot = max((ROOT / "out_school" / "shots" / f"poster_{sid}.{x}" for x in ("png", "jpg")), key=lambda f: f.stat().st_mtime if f.exists() else 0)
    if shot.exists():
        Image.open(shot).convert("RGB").save(assets / "scene" / f"school_{sid}.jpg", quality=86)
        e["poster"] = f"assets/scene/school_{sid}.jpg"
    if sid == "lobby" and lobby.get("photo"):
        e["photo"] = lobby["photo"]
    spots.append(e)
bld = {"spots": spots}
print("spaces:", [s["id"] for s in out], "| building spots:", [s["id"] for s in spots])

(ROOT / "viewer" / "spaces.js").write_text("// Generated by make_spaces.py. Do not edit by hand.\nwindow.VIEWER_SPACES = "
                                           + json.dumps(out, ensure_ascii=False, indent=1) + ";\nwindow.VIEWER_BUILDING = " + json.dumps(bld, ensure_ascii=False) + ";\n", encoding="utf-8")
