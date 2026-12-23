"""잡음 제거 준비: python lm_fill.py <폴더> 구역...  -> <구역>_fill.npy (넓게 펼친 그림), <구역>_pos.npy (조각이 놓인 자리)
1) 빈칸은 같은 조각 안의 부드러운 평균으로 메운다 (가까운 점 하나로 메우면 잡음이 줄무늬로 늘어난다)
2) 조각마다 여백을 둘러 떼어 놓고, 여백과 빈칸에는 '부드러운 값 x 이 조각의 잡음을 아무렇게나 뽑은 것'을 넣는다
   (붙어 있으면 옆 조각과 구분하지 못하고, 거울처럼 비추면 잡음이 규칙적인 무늬가 되어 지워지지 않는다)"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2
import numpy as np
D = Path(__file__).parent / sys.argv[1]
PAD = 14


def smooth(p, q, r):
    """잡음이 있는 값 p 를 있는 곳(q)만 세어 반지름 r 로 고르게"""
    k = (2 * r + 1, 2 * r + 1)
    n, d = p * q[..., None], q
    for _ in range(2):
        n, d = cv2.blur(n, k, borderType=cv2.BORDER_CONSTANT), cv2.blur(d, k, borderType=cv2.BORDER_CONSTANT)
    return n.reshape(p.shape), d


def job(z):
    a = np.load(D / f"{z}.npy").astype(np.float32)
    v, m = np.nan_to_num(a[..., :3], nan=0, posinf=0), (a[..., 3] > .5)
    isl, rng = np.load(D / f"{z}_isl.npy"), np.random.default_rng(3)
    W = 4096
    pos, x0, y0, tall = np.zeros((len(isl), 2), np.int32), 0, 0, 0
    for n in np.argsort(-isl[:, 3], kind="stable"):            # 높은 것부터 줄지어 놓기
        w, h = isl[n, 2] + 2 * PAD, isl[n, 3] + 2 * PAD
        if x0 + w > W:
            x0, y0, tall = 0, y0 + tall, 0
        pos[n] = x0 + PAD, y0 + PAD
        x0 += w; tall = max(tall, h)
    out = np.zeros((y0 + tall, W, 3), np.float32)
    for (x, y, w, h), (cx, cy) in zip(isl, pos):
        p, q = v[y:y + h, x:x + w], m[y:y + h, x:x + w].astype(np.float32)
        if not q.any():
            continue
        p, q = np.pad(p * q[..., None], ((PAD, PAD), (PAD, PAD), (0, 0))), np.pad(q, PAD)
        S, todo = np.zeros_like(p), np.ones(q.shape, bool)
        for r in (4, 12, 36, 108):                             # 부드러운 값: 가까운 곳부터
            n, d = smooth(p, q, r)
            ok = todo & (d > .06)
            S[ok] = n[ok] / d[ok][:, None]
            todo &= ~ok
            if not todo.any():
                break
        S[todo] = p.sum((0, 1)) / q.sum()
        on = q > .5
        ratio = (p[on] + .002) / (S[on] + .002)
        off = ~on
        pick = ratio[rng.integers(0, len(ratio), int(off.sum()))]
        p[off] = np.maximum((S[off] + .002) * pick - .002, 0)
        out[cy - PAD:cy + h + PAD, cx - PAD:cx + w + PAD] = p
    np.save(D / f"{z}_fill.npy", out)
    np.save(D / f"{z}_pos.npy", pos)
    return z, out.shape[0]


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        print("FILL", *ex.map(job, sys.argv[2:]))
