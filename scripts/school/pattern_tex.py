# 이어 붙여도 티가 안 나는 무늬 텍스처를 만든다: python pattern_tex.py  -> viewer/assets/tex/*.jpg, *.png + patterns.json
# 색이 있는 무늬(바닥·천장)는 그대로 쓰고, 나머지는 평균 1 로 맞춘 밝기 무늬라 재질 색에 곱해 쓴다.
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parent / "viewer" / "assets" / "tex"
OUT.mkdir(parents=True, exist_ok=True)
META = {}


def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255


def noise(n, beta, seed, stretch=(1, 1)):
    """주기적인 1/f 잡음 (평균 0, 표준편차 1)"""
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.standard_normal((n, n)))
    fy, fx = np.meshgrid(np.fft.fftfreq(n) * n * stretch[1], np.fft.fftfreq(n) * n * stretch[0], indexing="ij")
    k = np.hypot(fx, fy); k[0, 0] = 1
    a = np.fft.ifft2(f / k ** beta).real
    a -= a.mean()
    return (a / a.std()).astype(np.float32)


def band(n, lo, hi, seed, stretch=(1, 1)):
    """주기적인 대역 잡음: 한 변에 lo..hi 번 물결"""
    r = np.random.default_rng(seed)
    f = np.fft.fft2(r.standard_normal((n, n)))
    fy, fx = np.meshgrid(np.fft.fftfreq(n) * n * stretch[1], np.fft.fftfreq(n) * n * stretch[0], indexing="ij")
    k = np.hypot(fx, fy)
    w = np.exp(-((np.log(np.maximum(k, 1e-3)) - np.log((lo * hi) ** .5)) / (np.log(hi / lo) / 2)) ** 2)
    w[0, 0] = 0
    a = np.fft.ifft2(f * w).real
    return (a / a.std()).astype(np.float32)


def chips(n, count, size, seed, soft=.7):
    """돌 알갱이 마스크 0..1 (가장자리가 반대편으로 이어짐)"""
    r = np.random.default_rng(seed)
    S = 2
    im = np.zeros((n * S, n * S), np.uint8)
    for _ in range(count):
        x, y = r.uniform(0, n * S, 2)
        a = max(.6, r.lognormal(np.log(size), .45)) * S
        b = a * r.uniform(.45, 1)
        ang = r.uniform(0, 180)
        for dx in (-n * S, 0, n * S):
            for dy in (-n * S, 0, n * S):
                cx, cy = x + dx, y + dy
                if -a * 2 < cx < n * S + a * 2 and -a * 2 < cy < n * S + a * 2:
                    cv2.ellipse(im, ((float(cx), float(cy)), (float(a * 2), float(b * 2)), float(ang)), 255, -1, cv2.LINE_AA)
    m = cv2.resize(im, (n, n), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    return m


def mixc(img, mask, col, a=1.0):
    m = (mask * a)[..., None]
    return img * (1 - m) + rgb(col) * m


def save(name, img, size, colored=False, q=90, **kw):
    if img.ndim == 2:
        img = np.repeat(img[..., None], 3, 2)
    im = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8))
    im.save(OUT / f"{name}.jpg", quality=q, subsampling=0)
    META[name] = dict(file=f"{name}.jpg", size=size, colored=colored, **kw)


def level(a, mean=.86):
    """평균 밝기를 mean 으로: 뷰어에서 1/mean 을 곱해 되돌린다"""
    return np.clip(a * mean / a.mean(), 0, 1)


def seams(n, tiles_x, tiles_y, w, offset=0.0, soft=1.0):
    """줄눈 마스크. 한 변에 tiles_x × tiles_y 장, 홀수 줄은 offset 만큼 밀림"""
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) + .5
    ty, tx = n / tiles_y, n / tiles_x
    row = np.floor(y / ty)
    xs = (x + (row % 2) * offset * tx) % tx
    dx, dy = np.minimum(xs, tx - xs), np.minimum(y % ty, ty - y % ty)
    s = lambda d: np.clip((w / 2 + soft - d) / soft, 0, 1)  # noqa: E731
    return np.maximum(s(dx), s(dy))


def tilevar(n, tx, ty, amp, seed, offset=0.0):
    r = np.random.default_rng(seed)
    v = r.uniform(-amp, amp, (ty, tx)).astype(np.float32)
    y, x = np.mgrid[0:n, 0:n]
    j = (y * ty // n) % ty
    i = np.floor(x * tx / n + (j % 2) * offset).astype(int) % tx
    return v[j, i]


N = 1024
# ---- 밝은 테라조 바닥: 0.365 m 타일 4x4 = 1.46 m
b = np.ones((N, N, 3), np.float32) * rgb("#cdc5b8")
b *= (1 + .004 * band(N, 2, 10, 1) + .02 * band(N, 90, 300, 2))[..., None]
b = mixc(b, chips(N, 5200, 1.7, 3), "#e6e0d3", .55)
b = mixc(b, chips(N, 4200, 1.4, 4), "#a3907a", .6)
b = mixc(b, chips(N, 3000, 1.2, 5), "#6f645a", .62)
b = mixc(b, chips(N, 1100, 1.5, 6), "#8c6f55", .55)
b *= (1 + tilevar(N, 4, 4, .013, 7))[..., None]
b = mixc(b, seams(N, 4, 4, 1.4), "#8f867a", .62)
save("floor", b, 1.46, True)
# ---- 짙은 타일
b = np.ones((N, N, 3), np.float32) * rgb("#7a7b7a")
b *= (1 + .006 * band(N, 3, 12, 11) + .05 * band(N, 100, 340, 12))[..., None]
b = mixc(b, chips(N, 5200, 1.6, 13), "#a9aaa8", .6)
b = mixc(b, chips(N, 6000, 1.5, 14), "#4d4e50", .7)
b = mixc(b, chips(N, 900, 1.6, 15), "#c9c8c4", .6)
b *= (1 + tilevar(N, 4, 4, .03, 16))[..., None]
b = mixc(b, seams(N, 4, 4, 1.4), "#4c4c4c", .6)
save("dark", b, 1.46, True)
# ---- 계단 테라조: 줄눈 없이 자잘한 알갱이
b = np.ones((N, N, 3), np.float32) * rgb("#bcb6aa")
b *= (1 + .004 * band(N, 2, 8, 21) + .035 * band(N, 100, 330, 22))[..., None]
b = mixc(b, chips(N, 6500, 1.6, 23), "#d9d4c8", .6)
b = mixc(b, chips(N, 5200, 1.5, 24), "#82796e", .62)
b = mixc(b, chips(N, 1800, 1.4, 25), "#575350", .6)
save("stair", b, 1.1, True)
# ---- 천장 텍스: 0.6x0.3 m, 반 장씩 엇갈림. 잔 벌레무늬 + 나사 자국
b = np.ones((N, N, 3), np.float32) * rgb("#e7e7e3")
b *= (1 + .002 * band(N, 2, 12, 31) + .012 * band(N, 60, 200, 32))[..., None]
r = np.random.default_rng(33)
f = np.zeros((N * 2, N * 2), np.uint8)
for _ in range(1500):                                        # 가는 벌레무늬 (주로 가로로)
    x, y = r.uniform(0, N * 2, 2); a = r.normal(0, .5); L = r.uniform(5, 17)
    p = [(x, y)]
    for _ in range(3):
        a += r.normal(0, .5); p.append((p[-1][0] + np.cos(a) * L / 3, p[-1][1] + np.sin(a) * L / 3))
    p = np.array(p)
    for dx in (-N * 2, 0, N * 2):
        for dy in (-N * 2, 0, N * 2):
            cv2.polylines(f, [np.int32((p + (dx, dy)) * 8)], False, int(r.uniform(90, 230)), 1, cv2.LINE_AA, 3)
f = cv2.resize(f, (N, N), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
b = mixc(b, f, "#a3a29c", .75)
b *= (1 + tilevar(N, 2, 4, .008, 34, .5))[..., None]
b = mixc(b, seams(N, 2, 4, 1.0, .5), "#b3b2ac", .6)
for j in range(4):                                           # 모서리 나사
    for i in range(2):
        for ex in (14, N // 2 - 14):
            for ey in (12, N // 4 - 12):
                cx = (i * N // 2 + ex + (N // 4 if j % 2 else 0)) % N; cy = j * N // 4 + ey
                cv2.circle(b, (cx, cy), 2, [float(v) for v in rgb("#bdbcb6")], -1, cv2.LINE_AA)
save("ceil", b, 1.2, True)
# ---- 칠한 벽: 롤러 자국과 옅은 얼룩
a = 1 + .004 * band(N, 2, 7, 41) + .007 * band(N, 30, 90, 42) + .009 * band(N, 140, 360, 43)
save("paint", level(a), 1.6)
# ---- 나무: u 방향으로 결
g = .55 * band(N, 4, 14, 51, (9, 1)) + .5 * band(N, 24, 90, 52, (14, 1)) + .35 * band(N, 120, 330, 53, (22, 1))
ring = np.sin(2 * np.pi * (np.mgrid[0:N, 0:N][0] / N * 9 + .55 * band(N, 1, 3, 54, (4, 1))))
a = 1 + .055 * g + .035 * ring
pores = np.clip(band(N, 90, 300, 55, (16, 1)) - 1.5, 0, 1.5) / 1.5
save("wood", level(a - .16 * pores), 1.0)
# ---- 금속: 결 있는 스테인리스
a = 1 + .035 * band(N, 60, 340, 61, (60, 1)) + .008 * band(N, 1, 5, 62)
save("metal", level(a), .8)
# ---- 천: 씨실·날실
y, x = np.mgrid[0:N, 0:N].astype(np.float32)
T = 2 * np.pi * 96 / N
w = np.where(((x * 96 / N).astype(int) + (y * 96 / N).astype(int)) % 2 == 0, np.abs(np.sin(x * T / 2)), np.abs(np.sin(y * T / 2)))
a = .84 + .20 * w + .012 * band(N, 4, 20, 71) + .03 * band(N, 80, 300, 72)
save("fabric", level(a, .8), .32)
# ---- 가죽
v = band(N, 60, 130, 81)
a = 1 - .10 * np.exp(-(v / .18) ** 2) + .012 * band(N, 3, 12, 82) + .02 * band(N, 120, 330, 83)
save("leather", level(a, .84), .45)
# ---- 흰 대리석
v = noise(N, 1.5, 91); v2 = noise(N, 1.3, 92)
a = np.ones((N, N, 3), np.float32) * rgb("#e8e9e8") * (1 + .006 * band(N, 2, 9, 93))[..., None]
a = mixc(a, np.exp(-((v + .4 * v2) / .05) ** 2), "#9fa3a8", .55)
a = mixc(a, np.exp(-((v2 - .8) / .07) ** 2), "#b9bbbd", .4)
save("stone", a, 1.6, True)
# ---- 검은 화강암
a = np.ones((N, N, 3), np.float32) * rgb("#29292d")
a = mixc(a, chips(N, 5200, 1.3, 101), "#6b6c72", .7); a = mixc(a, chips(N, 1200, 1.2, 102), "#b9bac0", .7)
save("granite", a, .7, True)
# ---- 강당 바닥 비닐 타일
a = 1 + .025 * band(N, 4, 16, 111, (4, 1)) + .03 * band(N, 60, 260, 112)
a = a * (1 + tilevar(N, 2, 2, .03, 113)) - .22 * seams(N, 2, 2, 1.4)
save("vinyl", level(a), .9)
# ---- 반투명 유리
a = 1 + .006 * band(N, 2, 6, 121) + .012 * band(N, 200, 400, 122)
save("frost", level(a, .9), 1.0)
# ---- 점자 블록: 0.3 m 판에 줄 돌기
n = 512
y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n
a = np.full((n, n), .86, np.float32)
for i in range(4):
    d = np.abs(x - (i + .5) / 4)
    inside = np.abs(y - .5) < .43
    a += np.where(inside & (d < .045), .10, 0) - np.where(inside & (d >= .045) & (d < .065), .16, 0)
a -= .22 * seams(n, 1, 1, 5)
save("tactile", np.clip(cv2.GaussianBlur(a, (0, 0), 1.2), 0, 1), .3)
# ---- 안내문 종이: 회색 글줄 (읽을 수 없는 무늬)
n = 512
im = Image.new("L", (n, n), 238); d = ImageDraw.Draw(im); r = np.random.default_rng(131)
d.rectangle((60, 40, 450, 74), fill=120)
for i in range(13):
    x = 60
    while x < 440:
        w = int(r.integers(18, 70)); d.rectangle((x, 104 + i * 30, min(x + w, 452), 114 + i * 30), fill=int(r.integers(120, 170))); x += w + 12
save("paper", np.asarray(im, np.float32) / 255, .34)
# ---- 게시판 그림: 하늘과 꽃 색면 (글자 없음)
n = 1024; h = 384
im = Image.new("RGB", (n, h), "#cfe6ee"); d = ImageDraw.Draw(im); r = np.random.default_rng(141)
for i in range(h):
    t = i / h; c = (np.array([168, 214, 232]) * (1 - t) + np.array([238, 240, 226]) * t).astype(int); d.line((0, i, n, i), fill=tuple(c))
d.polygon([(0, h), (0, h - 70), (260, h - 110), (560, h - 62), (820, h - 100), (n, h - 60), (n, h)], fill="#9fcf86")
for _ in range(240):
    x, y = r.choice([r.uniform(0, 260), r.uniform(n - 260, n)]), r.uniform(0, h); s = r.uniform(5, 15)
    d.ellipse((x - s, y - s, x + s, y + s), fill=["#f3b9c9", "#f7d3dd", "#eea3b8"][int(r.integers(3))])
for i in range(3):
    d.rounded_rectangle((330, 70 + i * 74, 700, 118 + i * 74), 14, fill=["#ffffff", "#f6e7a6", "#ffffff"][i])
im.resize((1024, 512)).save(OUT / "poster.jpg", quality=88); META["poster"] = dict(file="poster.jpg", image=True)


# ---- 비상구 표시 (달리는 사람과 문)
def pictogram():
    W, Hh = 512, 292
    im = Image.new("RGB", (W * 2, Hh * 2), "#18a673"); d = ImageDraw.Draw(im); S = 2
    P = lambda *p: [(x * S, y * S) for x, y in p]  # noqa: E731
    d.rectangle((*P((296, 30))[0], *P((452, 262))[0]), fill="#f6fffb")
    d.rectangle((*P((312, 46))[0], *P((436, 262))[0]), fill="#e8fff6")
    G = "#0d8a5c"; O = "#f6fffb"
    d.ellipse((*P((234, 40))[0], *P((276, 82))[0]), fill=O)
    line = lambda pts, w, c=O: d.line(P(*pts), fill=c, width=w * S, joint="curve")  # noqa: E731
    line([(244, 96), (214, 168)], 40); line([(214, 166), (258, 200), (240, 256)], 22); line([(212, 168), (180, 214), (122, 218)], 22)
    line([(246, 100), (292, 130), (326, 118)], 17); line([(236, 98), (184, 112), (166, 156)], 17)
    line([(60, 146), (128, 146)], 14); d.polygon(P((28, 146), (72, 114), (72, 178)), fill=O); _ = G
    return im.resize((W, Hh), Image.LANCZOS)


pictogram().save(OUT / "exit.png"); META["exit"] = dict(file="exit.png", image=True, glow=True)


# ---- 층별 안내판 (이름 없이 배치 막대만)
def info():
    W, Hh = 590, 890
    im = Image.new("RGB", (W, Hh), "#17161a"); d = ImageDraw.Draw(im)
    f = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s)  # noqa: E731
    d.text((W / 2, 52), "INFORMATION", font=f(48), fill="#e08a3a", anchor="mm")
    r = np.random.default_rng(5)
    for i in range(4):
        y = 170 + i * 168
        d.text((62, y + 40), f"{4 - i}F", font=f(40), fill="#e08a3a", anchor="mm")
        d.rectangle((130, y - 34, 520, y - 2), fill="#b9bd8f"); d.rectangle((130, y + 4, 540, y + 62), fill="#dcdfe6")
        x = 130
        while x < 500:
            w = int(r.integers(46, 92)); d.line((x, y + 4, x, y + 62), fill="#8d919c", width=3)
            d.rectangle((x + 12, y + 26, min(x + w - 10, 530), y + 34), fill="#7c808b"); d.rectangle((x + 14, y - 22, min(x + w - 14, 512), y - 15), fill="#6d7050"); x += w
    return im


info().save(OUT / "info.jpg", quality=90); META["info"] = dict(file="info.jpg", image=True)

for k_, v_ in META.items():                                   # 색 있는 무늬의 평균색 (조명 계산에 씀)
    im = np.asarray(Image.open(OUT / v_["file"]).convert("RGB"), np.float32) / 255
    lin = np.where(im <= .04045, im / 12.92, ((im + .055) / 1.055) ** 2.4)
    v_["mean"] = [round(float(x), 4) for x in lin.reshape(-1, 3).mean(0)]
(OUT / "patterns.json").write_text(json.dumps(META, indent=1), encoding="utf-8")
sheet = [cv2.resize(cv2.imread(str(OUT / v["file"])), (300, 300)) for v in META.values()]
while len(sheet) % 7:
    sheet.append(np.zeros_like(sheet[0]))
cv2.imwrite(str(Path(__file__).parent / "out_school" / "patterns.jpg"), np.vstack([np.hstack(sheet[i:i + 7]) for i in range(0, len(sheet), 7)]))
print(len(META), "patterns", sum((OUT / v["file"]).stat().st_size for v in META.values()) // 1024, "KB")
