"""빈칸을 가까운 값으로 메운다: python lm_fill.py <폴더> 구역...  -> <구역>_fill.npy (float32 RGB)"""
import sys
from pathlib import Path
import cv2
import numpy as np
D = Path(__file__).parent / sys.argv[1]
for z in sys.argv[2:]:
    a = np.load(D / f"{z}.npy").astype(np.float32)
    m = a[..., 3] > .5
    _, lab = cv2.distanceTransformWithLabels((~m).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(m)
    lut = np.zeros((lab.max() + 1, 2), np.int32); lut[lab[ys, xs]] = np.stack([ys, xs], 1)
    f = lut[lab]
    np.save(D / f"{z}_fill.npy", np.nan_to_num(a[f[..., 0], f[..., 1], :3], nan=0, posinf=0))
