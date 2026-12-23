# 과제연구실·로비 모델링

사진을 보고 [EX-CAD](https://github.com/sungsichan12-sys/EX-CAD)(Blender 5.2.1 기반)로 만든 3D 모델과 확인용 뷰어입니다.

**뷰어: https://dohye0508.github.io/ishs-room-modeling/**

- `docs/` — 확인용 뷰어 (GitHub Pages). 오브젝트 23종 상하좌우 회전 보기 + 원본 사진 비교, 로비 둘러보기
- `models/` — `.blend`, `.glb` (오브젝트별 GLB는 `models/objects/`)
- `scripts/` — 모델 생성 스크립트 (`build_scene.py`, `build_lobby.py`, `textures.py`, `phototex.py`), 뷰어 자산 생성 `make_viewer.ps1`

## 다시 만들기

```
blender -b --factory-startup --python scripts/build_scene.py -- <EX-CAD 경로> <출력 폴더> [catalog]
blender -b --factory-startup --python scripts/build_lobby.py -- <EX-CAD 경로>
```

## 참고

- 치수는 사진 기반 추정값입니다.
- 절차적 질감(테라조, 목재 등)은 `.blend`와 렌더에만 들어 있고 `.glb`에는 단색으로 내보내집니다.
