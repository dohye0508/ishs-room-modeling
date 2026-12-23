"""GLB 안에 들어 있는 구운 텍스처의 노이즈를 지운다(다시 굽지 않는다).
사용: python denoise_glb.py <in.glb> <out.glb> [h]
"""
import sys, json, struct
import numpy as np, cv2

src, dst = sys.argv[1], sys.argv[2]
H = float(sys.argv[3]) if len(sys.argv) > 3 else 9
SCALE = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0     # 텍스처를 줄여 브라우저 메모리를 아낀다


def denoise(im, tile=512, pad=16):
    """메모리가 모자란 PC 에서도 돌도록 조각내어 지운다."""
    out = im.copy()
    h, w = im.shape[:2]
    for y in range(0, h, tile):
        for x in range(0, w, tile):
            y0, x0, y1, x1 = max(0, y - pad), max(0, x - pad), min(h, y + tile + pad), min(w, x + tile + pad)
            d = cv2.fastNlMeansDenoisingColored(np.ascontiguousarray(im[y0:y1, x0:x1]), None, H, H, 7, 21)
            out[y:min(h, y + tile), x:min(w, x + tile)] = d[y - y0:y - y0 + min(tile, h - y), x - x0:x - x0 + min(tile, w - x)]
    return out


data = open(src, "rb").read()
magic, ver, total = struct.unpack_from("<III", data, 0)
jl, jt = struct.unpack_from("<II", data, 12)
js = json.loads(data[20:20 + jl])
bl, bt = struct.unpack_from("<II", data, 20 + jl)
blob = data[28 + jl:28 + jl + bl]
views = js["bufferViews"]
img_views = {im["bufferView"]: im for im in js.get("images", []) if "bufferView" in im}
out, n = bytearray(), 0
for i, v in enumerate(views):
    chunk = blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
    if i in img_views:
        im = cv2.imdecode(np.frombuffer(chunk, np.uint8), cv2.IMREAD_COLOR)
        if im is not None and min(im.shape[:2]) >= 64:
            if SCALE < 1 and min(im.shape[:2]) > 256:       # 먼저 줄이면 4픽셀 평균으로 노이즈가 절반이 된다
                im = cv2.resize(im, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA)
            if H > 0:
                im = denoise(im)
            ok, enc = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 90])
            chunk, n = enc.tobytes(), n + 1
            img_views[i]["mimeType"] = "image/jpeg"
    while len(out) % 4: out.append(0)
    v["byteOffset"], v["byteLength"] = len(out), len(chunk)
    out += chunk
while len(out) % 4: out.append(0)
js["buffers"][0]["byteLength"] = len(out)
j = json.dumps(js, separators=(",", ":")).encode()
j += b" " * (-len(j) % 4)
with open(dst, "wb") as f:
    f.write(struct.pack("<III", magic, ver, 12 + 8 + len(j) + 8 + len(out)))
    f.write(struct.pack("<II", len(j), jt)); f.write(j)
    f.write(struct.pack("<II", len(out), bt)); f.write(out)
print("denoised", n, "textures ->", dst)
