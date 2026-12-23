# 원본 사진의 평면 영역을 펴서(원근 보정) 텍스처로 만들고, 판 파트에 입힌다.
from pathlib import Path

import bpy
import numpy as np

PHOTOS = Path.home() / "Downloads" / "모델링할거"
TEX = Path(__file__).parent / "tex"
# 원본 픽셀 좌표의 네 모서리 (좌상, 우상, 우하, 좌하)
SPECS = {
    "evac_map": ("KakaoTalk_20261223_131416536.jpg", [(356, 1326), (2496, 1338), (2442, 2428), (402, 2378)],
                 1400, 1000),
    "vent_controller": ("KakaoTalk_20261223_131416536.jpg", [(528, 251), (1240, 254), (1272, 1180), (646, 1189)],
                        730, 1000),
}


def rectify(name, force=False):
    photo, corners, w, h = SPECS[name]
    out = TEX / f"{name}.png"
    src_path = PHOTOS / photo
    if out.exists() and not force:
        return out
    if not src_path.exists():
        return None
    TEX.mkdir(exist_ok=True)
    img = bpy.data.images.load(str(src_path))
    W, H = img.size
    px = np.empty(W * H * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(H, W, 4)[::-1, :, :3]
    bpy.data.images.remove(img)
    rows = []
    for (x, y), (u, v) in zip(corners, ((0, 0), (1, 0), (1, 1), (0, 1))):
        rows.append([u, v, 1, 0, 0, 0, -x * u, -x * v, -x])
        rows.append([0, 0, 0, u, v, 1, -y * u, -y * v, -y])
    m = np.linalg.svd(np.array(rows, float))[2][-1].reshape(3, 3)
    uu, vv = np.meshgrid((np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h)
    z = m[2, 0] * uu + m[2, 1] * vv + m[2, 2]
    sx = np.clip((m[0, 0] * uu + m[0, 1] * vv + m[0, 2]) / z, 0, W - 1.001)
    sy = np.clip((m[1, 0] * uu + m[1, 1] * vv + m[1, 2]) / z, 0, H - 1.001)
    x0, y0 = sx.astype(int), sy.astype(int)
    fx, fy = (sx - x0)[..., None], (sy - y0)[..., None]
    res = (px[y0, x0] * (1 - fx) * (1 - fy) + px[y0, x0 + 1] * fx * (1 - fy)
           + px[y0 + 1, x0] * (1 - fx) * fy + px[y0 + 1, x0 + 1] * fx * fy)
    # 화이트 밸런스: 가장 밝은 영역을 중성 흰색으로
    gain = 0.96 / np.maximum(np.percentile(res.reshape(-1, 3), 97, axis=0), 1e-3)
    res = np.clip(res * gain, 0, 1)
    rgba = np.concatenate([res[::-1], np.ones((h, w, 1), np.float32)], axis=2).astype(np.float32)
    new = bpy.data.images.new(name, w, h, alpha=False)
    new.pixels.foreach_set(rgba.ravel())
    new.filepath_raw, new.file_format = str(out), "PNG"
    new.save()
    bpy.data.images.remove(new)
    return out


_mats = {}


def apply(obj, name, rough=0.35):
    """XZ 평면 판(앞면 -Y)의 앞면에 사진 텍스처를 입힌다. 사진이 없으면 False."""
    path = rectify(name)
    if path is None:
        return False
    me = obj.data
    xs, zs = [v.co.x for v in me.vertices], [v.co.z for v in me.vertices]
    x0, z0, w, h = min(xs), min(zs), max(xs) - min(xs), max(zs) - min(zs)
    uv = me.uv_layers.new(name="UVMap") if not me.uv_layers else me.uv_layers[0]
    for loop in me.loops:
        co = me.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = ((co.x - x0) / w, (co.z - z0) / h)
    mat = _mats.get(name)
    if mat is None:
        mat = bpy.data.materials.new("photo_" + name)
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        bsdf = nodes.get("Principled BSDF")
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(path))
        tex.extension = "EXTEND"
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = rough
        mat["tex"] = "photo"
        _mats[name] = mat
    me.materials.clear()
    me.materials.append(mat)
    return True


if __name__ == "__main__":
    for key in SPECS:
        print("RECTIFIED", rectify(key, force=True))
