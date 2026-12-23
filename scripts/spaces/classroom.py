# 신관 2층 일반 교실 (대표 하나). 원점 = 앞벽(칠판)·바깥 창 쪽 모서리.
# X = 앞(0, 칠판) -> 뒤(L, 게시판·사물함), Y = 바깥 창(0) -> 복도 쪽 벽(W).
L, W = 9.0, 7.2
MINT = "#c6ebdd"
WOOD, WOOD_D = "#c79a5b", "#a97d44"
GRAY = "#8f9396"
START = (1.3, 6.3, -90)
WORLD = 0.3


def desk_set(k, parent, x, y, i):
    """책상+의자 한 벌(부품 6개). 학생은 -X(칠판)를 본다. 로컬: 책상 원점, 의자는 +Y."""
    a = k.place(k.asm("Desk%02d" % i, parent), (x, y, 0), -90)
    k.tx(k.box(a, "top", (0.65, 0.45, 0.025), (0, 0, 0.70), col="#d9b98a", rough=0.4, fin="WOOD"), "wood")
    k.part(a, "posts", [k.R(0.045, 0.06, (-0.27, 0)), k.R(0.045, 0.06, (0.27, 0)), k.R(0.5, 0.02, (0, 0.17))],
           0.70, loc=(0, 0, 0), col=GRAY, **k.METAL)
    k.part(a, "feet", [k.R(0.05, 0.44, (-0.27, 0)), k.R(0.05, 0.44, (0.27, 0))], 0.03, loc=(0, 0, 0),
           col=GRAY, **k.METAL)
    k.box(a, "seat", (0.40, 0.40, 0.03), (0, 0.50, 0.42), col=k.GREEN_CHAIR, rough=0.45, **k.PL)
    k.box(a, "back", (0.38, 0.03, 0.38), (0, 0.70, 0.45), col=k.GREEN_CHAIR, rough=0.45, **k.PL)
    k.part(a, "legs", [k.R(0.025, 0.025, (sx * 0.17, 0.50 + sy * 0.17)) for sx in (-1, 1) for sy in (-1, 1)],
           0.42, loc=(0, 0, 0), col=GRAY, **k.METAL)
    return a


def grid_window(k, a, w, h, zc, cols, rows, frame, glass, bar=0.06, mid=None):
    """벽 부착 격자 창(부품 2개). 원점 = 벽면 바닥 중심, 앞 -Y."""
    cw = (w - bar * (cols + 1)) / cols
    mid = bar if mid is None else mid
    ch = (h - 2 * bar - mid * (rows - 1)) / rows
    holes = [k.R(cw, ch, (-w / 2 + bar + cw / 2 + i * (cw + bar), -h / 2 + bar + ch / 2 + j * (ch + mid)))
             for i in range(cols) for j in range(rows)]
    k.plate(a, "glass", w - 0.02, h - 0.02, 0.012, z=zc, col=glass, rough=0.08, **k.PL)
    o = k.plate(a, "frame", w, h, 0.05, z=zc, shapes=[k.R(w, h)] + holes, col=frame, rough=0.5, fin="WOOD")
    return o


def door(k, a):
    """닫힌 나무 외여닫이문 + 위 채광창(부품 5개). 원점 = 벽면 바닥 중심, 앞 -Y."""
    k.plate(a, "frame", 1.08, 2.62, 0.06, z=1.31,
            shapes=[k.R(1.08, 2.62), k.R(0.92, 2.06, (0, -1.31 + 1.05)), k.R(0.92, 0.40, (0, -1.31 + 2.36))],
            col=WOOD_D, rough=0.5, fin="WOOD")
    k.tx(k.plate(a, "leaf", 0.93, 2.07, 0.04, z=1.05, col=WOOD, rough=0.45, fin="WOOD"), "wood")
    k.plate(a, "transom", 0.93, 0.41, 0.015, z=2.36, col="#27312f", rough=0.1, **k.PL)
    k.plate(a, "slot", 0.34, 0.07, 0.004, x=0.0, z=1.45, y=-0.04, col="#1a1c1d", rough=0.2, **k.PL)
    k.box(a, "handle", (0.03, 0.05, 0.16), (-0.38, -0.065, 0.95), col=k.CHROME, **k.METAL)


def build(k):
    H = k.H
    s = k.asm("Room")
    k.tx(k.box(s, "floor", (L + 0.3, W + 0.3, 0.05), (L / 2, W / 2, -0.05), col="#e6e4dc", rough=0.25, **k.PL),
         "terrazzo")
    t = 0.075
    k.wall(s, "W_front", (-t, W + 0.15), (-t, -0.15), col=MINT)
    k.wall(s, "W_window", (-0.15, -t), (L + 0.15, -t), col=MINT)
    k.wall(s, "W_back", (L + t, -0.15), (L + t, W + 0.15), col=MINT)
    k.wall(s, "W_corr", (L + 0.15, W + t), (-0.15, W + t), col=MINT)

    # ---- 천장
    c = k.asm("Ceiling")
    k.tx(k.box(c, "slab", (L + 0.3, W + 0.3, 0.04), (L / 2, W / 2, H), col="#f1f0ec", rough=0.9, **k.PL),
         "ceiling_tile")
    n = 0
    for x in (1.8, 4.5, 7.2):
        for y in (1.4, 3.6, 5.8):
            n += 1
            a = k.place(k.asm("LED%d" % n, c), (x, y, H))
            k.box(a, "body", (1.24, 0.34, 0.02), (0, 0, -0.02), col="#e4e5e3", **k.PL)
            k.box(a, "lens", (1.18, 0.28, 0.003), (0, 0, -0.023), col="#ffffff", emit=3.0, **k.PL)
            k.area("L%d" % n, (x, y, H - 0.1), 50, 1.0)
    a = k.place(k.asm("AC", c), (5.85, 3.6, H)); k.ac_cassette(a)
    a = k.place(k.asm("Projector", c), (3.15, 3.6, H))
    k.cyl(a, "pole", 0.02, 0.22, (0, 0, -0.22), "Z", col="#d8d8d6", **k.METAL)
    k.box(a, "body", (0.30, 0.36, 0.11), (0, 0, -0.33), col="#f2f2ef", rough=0.4, **k.PL)
    k.cyl(a, "lens", 0.035, 0.02, (-0.17, 0.08, -0.275), "X", col="#16181a", rough=0.1, **k.PL)

    # ---- 앞벽: 칠판, 스피커, 시계, 칠판등, 스크린 케이스
    a = k.place(k.asm("Chalkboard", s), (0, 3.6, 0), 90)
    k.plate(a, "frame", 4.90, 1.30, 0.03, z=1.45, col=k.ALU, **k.METAL)
    k.plate(a, "board", 4.80, 1.20, 0.036, z=1.45, col="#1f5c3d", rough=0.85, **k.PL)
    k.box(a, "tray", (4.80, 0.08, 0.02), (0, -0.07, 0.80), col=k.ALU, **k.METAL)
    k.box(a, "spk_l", (0.20, 0.20, 0.30), (-2.62, -0.12, 2.12), col="#18191a", rough=0.6, **k.PL)
    k.box(a, "spk_r", (0.20, 0.20, 0.30), (2.62, -0.12, 2.12), col="#18191a", rough=0.6, **k.PL)
    k.cyl(a, "clock", 0.15, 0.03, (0.25, -0.03, 2.33), "Y", col="#f4f4f0", rough=0.3, **k.PL)
    k.box(a, "screen_case", (2.6, 0.10, 0.10), (-1.3, -0.16, H - 0.10), col="#f0f0ed", **k.PL)
    k.box(a, "board_light", (3.6, 0.07, 0.04), (0.2, -0.55, H - 0.04), col="#ffffff", emit=2.0, **k.PL)

    # ---- 뒷벽: 게시판, 사물함
    a = k.place(k.asm("Bulletin", s), (L, 4.85, 0), -90)
    k.plate(a, "frame", 2.60, 1.25, 0.02, z=1.55, col="#2350b8", rough=0.5, **k.PL)
    k.tx(k.plate(a, "felt", 2.44, 1.00, 0.026, z=1.50, col="#7f858b", rough=0.9, fin="FABRIC"), "fabric")
    k.plate(a, "papers", 0.3, 0.4, 0.028, z=1.5,
            shapes=[k.R(0.34, 0.26, (-0.95, 0.05)), k.R(0.36, 0.46, (0.85, 0.0))], col="#f3f1ea", **k.PL)
    a = k.place(k.asm("Lockers", s), (L, 1.95, 0), -90)
    k.tx(k.box(a, "body", (2.72, 0.45, 1.76), (0, -0.225, 0), col=WOOD_D, rough=0.5, fin="WOOD"), "wood")
    cells = [(-1.155 + i * 0.385, 0.455 + j * 0.86) for i in range(7) for j in range(2)]
    k.tx(k.plate(a, "doors", 1, 1, 0.014, y=-0.45, shapes=[k.R(0.365, 0.83, p) for p in cells], col=WOOD,
                 rough=0.45, fin="WOOD"), "wood")
    k.plate(a, "handles", 1, 1, 0.012, y=-0.464,
            shapes=[k.R(0.035, 0.07, (px - 0.13, pz + (0.25 if pz > 1 else -0.25))) for px, pz in cells],
            col=k.STEEL, **k.METAL)

    # ---- 복도 쪽 벽(y=W): 문 2, 나무 격자 창 2, 게시물, 개수대
    for i, x in enumerate((0.80, 8.30)):
        a = k.place(k.asm("Door%d" % i, s), (x, W, 0)); door(k, a)
    for i, x in enumerate((2.85, 5.10)):
        a = k.place(k.asm("CorrWin%d" % i, s), (x, W, 0))
        grid_window(k, a, 1.65, 1.30, 1.65, 2, 2, WOOD_D, "#2b3835", bar=0.07, mid=0.12)
    a = k.place(k.asm("Notice", s), (3.98, W, 0))
    k.plate(a, "sheet", 0.50, 0.62, 0.01, z=1.45, col="#f1efe9", rough=0.6, **k.PL)
    a = k.place(k.asm("Sink", s), (6.85, W, 0))
    k.box(a, "cabinet", (1.20, 0.55, 0.80), (0, -0.275, 0), col="#eeeeea", rough=0.4, **k.PL)
    k.box(a, "top", (1.24, 0.58, 0.04), (0, -0.29, 0.80), col=k.STEEL, **k.METAL)
    k.box(a, "basin", (0.55, 0.36, 0.004), (0.2, -0.29, 0.84), col="#6d7072", rough=0.3, **k.METAL)
    k.cyl(a, "faucet", 0.015, 0.25, (0.2, -0.08, 0.84), "Z", col=k.CHROME, **k.METAL)
    k.plate(a, "mirror", 0.30, 0.42, 0.012, x=-0.75, z=1.50, col="#aab6b8", rough=0.05, metal=0.8, **k.PL)

    # ---- 바깥 창(y=0): 흰 알루미늄 창 2조(밤 유리) + 민트색 블라인드
    for i, x in enumerate((2.75, 6.25)):
        a = k.place(k.asm("OutWin%d" % i, s), (x, 0, 0), 180)
        grid_window(k, a, 3.0, 1.40, 1.60, 4, 1, "#d9dcdc", "#1c2733", bar=0.05)
        k.tx(k.plate(a, "blind", 1, 1, 0.012, y=-0.06,
                     shapes=[k.R(1.47, 0.95, (-0.75, 1.86)), k.R(1.47, 1.10, (0.75, 1.785))],
                     col="#a6dcd8", rough=0.8, fin="FABRIC"), "fabric")
        k.cyl(a, "rail", 0.018, 3.0, (-1.5, -0.10, 1.12), "X", col=k.STEEL, **k.METAL)

    # ---- 교탁(전자 교탁), 앞쪽 창가
    a = k.place(k.asm("Lectern", s), (1.15, 1.35, 0), 90)
    k.box(a, "body", (0.75, 0.60, 0.98), (0, 0, 0), col="#e9e6da", rough=0.4, **k.PL)
    k.box(a, "top", (0.82, 0.66, 0.03), (0, 0, 0.98), col="#3a3d40", rough=0.4, **k.PL)
    k.box(a, "stripe", (0.06, 0.61, 0.90), (0.20, 0, 0.04), col="#2a2c2e", rough=0.4, **k.PL)

    # ---- 책상+의자 20벌 (4줄 x 5열)
    f = k.asm("Desks", s)
    i = 0
    for x in (2.7, 3.95, 5.2, 6.45):
        for y in (1.3, 2.45, 3.6, 4.75, 5.9):
            i += 1
            desk_set(k, f, x, y, i)

    # ---- 카메라
    k.camera("Cam_Overview", (-3.5, -6.5, 11.0), (L / 2, W / 2, 0.5), 28)
    k.camera("Cam_t0228", (0.9, 6.3, 1.55), (7.5, 1.5, 1.1), 15)
    k.camera("Cam_t0240", (4.6, 6.7, 1.55), (6.3, 0.0, 1.2), 14)
    k.camera("Cam_t0336", (8.0, 4.4, 1.55), (0.0, 3.8, 1.3), 15)
    k.camera("Cam_t0366", (4.6, 1.85, 1.55), (4.2, 7.2, 1.35), 14)
