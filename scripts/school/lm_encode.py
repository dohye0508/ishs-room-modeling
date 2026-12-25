"""구역별 빛의 양(<구역>.npy)을 잡음 제거해 웹용 그림으로: python lm_encode.py <폴더> [구역 ...]
저장값 = sRGB(부드럽게 눌러 담은 L / 2). 뷰어는 다시 2배 해서 쓴다."""
import sys
from pathlib import Path

import cv2
import numpy as np

D = Path(__file__).parent / sys.argv[1]
zones = sys.argv[2:] or [p.stem for p in sorted(D.glob("*.npy"))]
SCALE = 2.0


def soft(x, k=1.35, top=SCALE):
    """k 까지는 그대로, 그 위는 top 으로 부드럽게 수렴"""
    y = np.maximum(x - k, 0)
    return np.where(x > k, k + (top - k) * (1 - np.exp(-y / (top - k))), x)


SAT = {"aud": .25, "c31": .3, "c32": .3, "c33": .3, "study": .3}                                       # 벽에 번진 색을 덜어 낸다 (카메라의 화이트밸런스처럼)
AMB = {"aud": .15}                                       # 방 전체에 고루 퍼진 빛을 조금 더해 천장과 구석이 죽지 않게


def thin(L, raw, m, isl):
    """몇 픽셀짜리 얇은 조각(창틀·문틀)은 그림 잡음 제거가 옆 조각과 섞어 버리므로, 조각마다 길이 방향으로만 평균 낸다"""
    n = 0
    for x, y, w, h in isl:
        if min(w, h) > 7:                          # 창틀처럼 구멍이 커서 실제 면이 가는 띠뿐인 조각
            q = m[y:y + h, x:x + w].astype(np.float32)
            if q.mean() < .45 and q.any():
                g = lambda v: cv2.GaussianBlur(v, (0, 0), 5, borderType=cv2.BORDER_CONSTANT)  # noqa: E731
                d = g(q)
                t = g(raw[y:y + h, x:x + w] * q[..., None]) / np.maximum(d, 1e-6)[..., None]
                ok = d > .01
                L[y:y + h, x:x + w][ok] = t[ok]
            continue
        p, q = raw[y:y + h, x:x + w], m[y:y + h, x:x + w].astype(np.float32)
        ax = 0 if w >= h else 1
        num, den = (p * q[..., None]).sum(ax), q.sum(ax)
        k = cv2.getGaussianKernel(41, 9)[:, 0] if len(den) > 41 else np.ones(2 * len(den) - 1)
        c = lambda v: np.convolve(v, k, "same" if len(den) > 41 else "valid")  # noqa: E731
        d = np.maximum(c(den), 1e-6)
        if den.sum() < 1:
            continue
        line = np.stack([c(num[:, i]) / d for i in range(3)], 1)
        a, b, e, f = max(0, x - 2), min(L.shape[1], x + w + 2), max(0, y - 2), min(L.shape[0], y + h + 2)
        idx = np.clip(np.arange(a, b) - x, 0, w - 1) if ax == 0 else np.clip(np.arange(e, f) - y, 0, h - 1)
        L[e:f, a:b] = line[idx][None] if ax == 0 else line[idx][:, None]
        n += 1
    return n


GAIN = {"c2r": .56, "c1l": .54, "c1r": .58, "c3f": .42}
BASE = .54 if sys.argv[1] == 'out_main' else .94      # 본관은 등이 밝아 자주동 로비와 같은 밝기로 낮춘다 (구역마다 다르면 이음매가 보인다)
for z in zones:
    a = np.load(D / f"{z}.npy")
    m = a[..., 3] > .5
    L = np.maximum(np.load(D / f"{z}_dn.npy").astype(np.float32), 0)
    L = cv2.bilateralFilter(np.log1p(L * 8), 9, .07, 3); L = np.expm1(L) / 8      # 남은 잔 얼룩
    wide, isl, L = L, np.load(D / f"{z}_isl.npy"), np.zeros_like(a[..., :3], np.float32)      # 펼친 그림에서 제자리로 (가장자리 여백 2 픽셀까지)
    for (x, y, w, h), (cx, cy) in zip(isl, np.load(D / f"{z}_pos.npy")):
        y0, y1, x0, x1 = max(0, y - 2), min(len(L), y + h + 2), max(0, x - 2), min(len(L), x + w + 2)
        L[y0:y1, x0:x1] = wide[cy + y0 - y:cy + y1 - y, cx + x0 - x:cx + x1 - x]
    thin(L, np.nan_to_num(a[..., :3].astype(np.float32)), m, np.load(D / f"{z}_isl.npy"))
    y = L @ np.array([.2126, .7152, .0722], np.float32)
    L = (y[..., None] + (L - y[..., None]) * SAT.get(z, .6)) * GAIN.get(z, BASE) + AMB.get(z, .11)
    e = np.clip(soft(L) / SCALE, 0, 1)
    s = np.where(e <= .0031308, e * 12.92, 1.055 * e ** (1 / 2.4) - .055)
    s = s * 255 + np.random.default_rng(0).uniform(-.5, .5, s.shape[:2])[..., None]
    im = np.clip(np.round(s), 0, 255).astype(np.uint8)
    cv2.imwrite(str(D / f"{z}_lm.jpg"), im[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, 0x111111])
    v = L[m].mean(1)
    print(z, a.shape[0], "cover", round(float(m.mean()), 2), "L p5/50/95", np.round(np.percentile(v, [5, 50, 95]), 2),
          "KB", (D / f"{z}_lm.jpg").stat().st_size // 1024)
