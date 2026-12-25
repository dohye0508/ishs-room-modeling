# ISHS EX-CAD 모델링 뷰어

사진과 360° 영상을 보고 [EX-CAD](https://github.com/sungsichan12-sys/EX-CAD)(Blender 5.2.1 기반)로 만든 3D 모델과 확인용 뷰어입니다.

**뷰어: https://dohye0508.github.io/ishs-room-modeling/**

학교 건물 안을 1인칭으로 걸어 다니는 화면 하나로 되어 있습니다. 오른쪽 위 **장소** 버튼으로 원하는 곳에 바로 갈 수 있습니다.

- **건물**: 자주동(로비 · 강당 · 1~3층 복도 · 계단 · 교실 · 자습실), 본관(중앙 홀 · 1~3층 복도 · 3층 스튜디오 · 동아리실 · 그룹토의실 · 정보실 · 북카페 · 역사관 · 무한상상실 · 4층 입지관), 창의동(필로티 · 1~3층 복도 · 계단 두 곳 · 화학실험실 · 심화화학기기실 · 물리 세미나실)이 연결 통로와 지붕길로 이어져 있습니다. 걸어 다니고, 계단을 오르고, 뛰고, 문을 여닫을 수 있습니다.
  - WASD 이동 · Shift 달리기 · Space 점프 · E 문 열기 · 화면을 끌어 둘러보기 (휴대폰: 왼쪽 스틱, 점프 버튼)

## 폴더

- `docs/` 뷰어 (GitHub Pages)
- `models/` `.blend`, `.glb` (건물은 `models/school/`, 따로 만든 오브젝트 23종은 `models/objects/`)
- `scripts/` 모델 생성 스크립트. 건물은 `scripts/school/`

## 건물 다시 만들기 (`scripts/school/`)

1. `run_school.sh` 구역별 모델을 만들어 하나로 합칩니다 (`school.py`, `join_school.py`).
2. `pattern_tex.py` 바닥·천장·나무 같은 반복 무늬를 만듭니다.
3. `bake_school.sh 2048 96` 조명을 계산하고 잡음을 지워 뷰어 자산으로 내보냅니다.
4. `selftest/shot.sh test 1` ~ `5` 문·계단·점프·벽 충돌을 브라우저에서 검사합니다.

치수는 사진과 영상에서 잰 추정값입니다. 영상에 찍히지 않은 방은 뷰어에 따로 표시합니다.
