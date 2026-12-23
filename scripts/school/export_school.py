# 합친 건물(out_school)의 결과를 뷰어 자산(viewer/assets/school)으로 옮긴다
import json
import shutil
from pathlib import Path

R = Path(__file__).parent
S, D = R / "out_school", R / "viewer" / "assets" / "school"
D.mkdir(parents=True, exist_ok=True)
d = json.loads((S / "school.json").read_text(encoding="utf-8"))
# 유리·금속에 비치는 모습을 찍는 상자(구역의 안쪽 크기)와 촬영 위치
CUBE = {"lobby": [[-.15, -11.15, 0], [11.25, 8.15, 2.84], [5.2, -1.6, 1.5]], "hall": [[-16.1, -2.63, 0], [0, 0, 2.84], [-7, -1.3, 1.5]],
        "corr2": [[-8.72, -2.63, 4.2], [32.3, .6, 6.67], [2, -1.3, 5.7]], "aud": [[11.45, -11.2, -1.2], [35.3, 8.7, 3.2], [19, -1.3, 1.2]],
        **{f"c3{i}": [[a, -9.98, 4.2], [b, -2.78, 6.9], [(a + b) / 2, -5.6, 5.8]] for i, a, b in ((1, 9.05, 16.4), (2, 16.4, 24.2), (3, 24.2, 32.3))},
        "study": [[16.4, .15, 4.2], [32.3, 9.15, 6.9], [24, 1.2, 5.8]]}
zones = []
for z in ("lobby", "hall", "corr2", "aud", "c31", "c32", "c33", "study"):
    for f in (f"{z}.glb", f"{z}_lm.jpg"):
        shutil.copy2(S / f, D / f)
    zones.append({"id": z, "cube": CUBE[z], **({"up": 2.2} if z in ("c31", "c32", "c33", "study") else {})})      # up: 이 높이 위에 있을 때만 그린다
out = {"zones": zones, "start": [4.2, -8.6, 0, -12], "solid": [[round(v, 3) for v in b] for b in d["solid"]],
       "doors": [{**x, "c": [round(v, 3) for v in x["c"]], "leaves": [{k: l[k] for k in ("node", "rz")} for l in x["leaves"]]} for x in d["doors"]]}
(D / "school.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
print("school", sum(f.stat().st_size for f in D.iterdir()) // 1024, "KB", len(out["solid"]), "solids", len(out["doors"]), "doors")
