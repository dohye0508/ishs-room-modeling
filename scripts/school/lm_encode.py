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


SAT = {"aud": .45}                                       # 벽에 번진 색을 덜어 낸다 (카메라의 화이트밸런스처럼)
GAIN = {}
for z in zones:
    a = np.load(D / f"{z}.npy")
    m = a[..., 3] > .5
    L = np.maximum(np.load(D / f"{z}_dn.npy").astype(np.float32), 0)
    y = L @ np.array([.2126, .7152, .0722], np.float32)
    L = (y[..., None] + (L - y[..., None]) * SAT.get(z, .6)) * GAIN.get(z, 1)
    e = np.clip(soft(L) / SCALE, 0, 1)
    s = np.where(e <= .0031308, e * 12.92, 1.055 * e ** (1 / 2.4) - .055)
    s = s * 255 + np.random.default_rng(0).uniform(-.5, .5, s.shape[:2])[..., None]
    im = np.clip(np.round(s), 0, 255).astype(np.uint8)
    cv2.imwrite(str(D / f"{z}_lm.jpg"), im[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 92, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, 0x111111])
    v = L[m].mean(1)
    print(z, a.shape[0], "cover", round(float(m.mean()), 2), "L p5/50/95", np.round(np.percentile(v, [5, 50, 95]), 2),
          "KB", (D / f"{z}_lm.jpg").stat().st_size // 1024)
