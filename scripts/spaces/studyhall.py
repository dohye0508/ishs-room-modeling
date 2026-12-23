# 신관 2층 자습실(칸막이 독서실 책상). 원점 = 출입문 쪽 끝벽(수납장 벽)·바깥 창 쪽 모서리.
# X = 수납장 끝벽(0) -> 먼 끝벽(L), Y = 바깥 창(0) -> 복도 쪽 벽(W).
L, W = 16.2, 9.0
MINT = "#c6ebdd"
WOOD, WOOD_D = "#c79a5b", "#a97d44"
GRAY = "#8f9396"
CHAIR = "#4a2f27"
START = (1.6, 7.6, -90)
WORLD = 0.3

SEAT_W, NSEAT = 0.80, 7          # 한 줄(한쪽) 7석
ROW_Y0 = 1.0                     # 줄의 창 쪽 끝
ROW_XS = (3.2, 5.8, 8.4, 11.0, 13.6)


def grid_window(k, a, w, h, zc, cols, rows, frame, glass, bar=0.06, mid=None):
    """벽 부착 격자 창(부품 2개). 원점 = 벽면 바닥 중심, 앞 -Y."""
    cw = (w - bar * (cols + 1)) / cols
    mid = bar if mid is None else mid
    ch = (h - 2 * bar - mid * (rows - 1)) / rows
    holes = [k.R(cw, ch, (-w / 2 + bar + cw / 2 + i * (cw + bar), -h / 2 + bar + ch / 2 + j * (ch + mid)))
             for i in range(cols) for j in range(rows)]
    k.plate(a, "glass", w - 0.02, h - 0.02, 0.012, z=zc, col=glass, rough=0.08, **k.PL)
    return k.plate(a, "frame", w, h, 0.05, z=zc, shapes=[k.R(w, h)] + holes, col=frame, rough=0.5, fin="WOOD")


def door(k, a):
    """닫힌 나무 외여닫이문 + 위 채광창(부품 5개). 원점 = 벽면 바닥 중심, 앞 -Y."""
    k.plate(a, "frame", 1.08, 2.62, 0.06, z=1.31,
            shapes=[k.R(1.08, 2.62), k.R(0.92, 2.06, (0, -1.31 + 1.05)), k.R(0.92, 0.40, (0, -1.31 + 2.36))],
            col=WOOD_D, rough=0.5, fin="WOOD")
    k.tx(k.plate(a, "leaf", 0.93, 2.07, 0.04, z=1.05, col=WOOD, rough=0.45, fin="WOOD"), "wood")
    k.plate(a, "transom", 0.93, 0.41, 0.015, z=2.36, col="#27312f", rough=0.1, **k.PL)
    k.plate(a, "slot", 0.34, 0.07, 0.004, x=0.0, z=1.45, y=-0.04, col="#1a1c1d", rough=0.2, **k.PL)
    k.box(a, "handle", (0.03, 0.05, 0.16), (-0.38, -0.065, 0.95), col=k.CHROME, **k.METAL)


def carrel_row(k, parent, x, i):
    """양면 칸막이 책상 한 줄(부품 7개). 줄은 Y 방향, 좌석은 +-X 를 본다. 로컬 원점 = 줄의 창 쪽 끝 중심."""
    a = k.place(k.asm("Carrel%d" % i, parent), (x, ROW_Y0, 0))
    ln = SEAT_W * NSEAT
    white = dict(col="#eceeea", rough=0.45, **k.PL)
    k.box(a, "spine", (0.025, ln, 1.20), (0, ln / 2, 0), **white)
    k.part(a, "dividers", [k.R(1.24, 0.022, (0, j * SEAT_W)) for j in range(NSEAT + 1)], 1.20,
           loc=(0, 0, 0), **white)
    k.tx(k.part(a, "tops", [k.R(0.58, ln - 0.03, (-0.31, ln / 2)), k.R(0.58, ln - 0.03, (0.31, ln / 2))], 0.025,
                loc=(0, 0, 0.71), col="#d9b98a", rough=0.4, fin="WOOD"), "wood")
    ys = [SEAT_W * (j + 0.5) for j in range(NSEAT)]
    k.part(a, "seats", [k.R(0.42, 0.42, (sx * 0.80, y)) for sx in (-1, 1) for y in ys], 0.05,
           loc=(0, 0, 0.42), col=CHAIR, rough=0.6, fin="FABRIC")
    k.part(a, "backs", [k.R(0.04, 0.40, (sx * 1.01, y)) for sx in (-1, 1) for y in ys], 0.40,
           loc=(0, 0, 0.47), col=CHAIR, rough=0.6, fin="FABRIC")
    k.part(a, "legs", [k.R(0.03, 0.03, (sx * (0.80 + dx), y + dy)) for sx in (-1, 1) for y in ys
                       for dx in (-0.18, 0.18) for dy in (-0.18, 0.18)], 0.42,
           loc=(0, 0, 0), col="#2a2b2c", **k.METAL)
    k.part(a, "shelf", [k.R(0.20, ln - 0.03, (-0.115, ln / 2)), k.R(0.20, ln - 0.03, (0.115, ln / 2))], 0.02,
           loc=(0, 0, 1.05), **white)
    return a


def build(k):
    H = k.H
    s = k.asm("Room")
    k.tx(k.box(s, "floor", (L + 0.3, W + 0.3, 0.05), (L / 2, W / 2, -0.05), col="#e6e4dc", rough=0.25, **k.PL),
         "terrazzo")
    t = 0.075
    k.wall(s, "W_end0", (-t, W + 0.15), (-t, -0.15), col=MINT)
    k.wall(s, "W_window", (-0.15, -t), (L + 0.15, -t), col=MINT)
    k.wall(s, "W_end1", (L + t, -0.15), (L + t, W + 0.15), col=MINT)
    k.wall(s, "W_corr", (L + 0.15, W + t), (-0.15, W + t), col=MINT)

    # ---- 천장: 텍스 + LED 평판등 5x3 + 천장형 에어컨 2
    c = k.asm("Ceiling")
    k.tx(k.box(c, "slab", (L + 0.3, W + 0.3, 0.04), (L / 2, W / 2, H), col="#f1f0ec", rough=0.9, **k.PL),
         "ceiling_tile")
    n = 0
    for x in (1.8, 4.95, 8.1, 11.25, 14.4):
        for y in (1.6, 4.5, 7.4):
            n += 1
            a = k.place(k.asm("LED%d" % n, c), (x, y, H))
            k.box(a, "body", (1.24, 0.34, 0.02), (0, 0, -0.02), col="#e4e5e3", **k.PL)
            k.box(a, "lens", (1.18, 0.28, 0.003), (0, 0, -0.023), col="#ffffff", emit=3.0, **k.PL)
            k.area("L%d" % n, (x, y, H - 0.1), 70, 1.0)
    for i, x in enumerate((6.5, 12.8)):
        a = k.place(k.asm("AC%d" % i, c), (x, 3.0, H)); k.ac_cassette(a)

    # ---- 끝벽(x=0): 흰 낮은 칸막이 수납장
    a = k.place(k.asm("Cubbies", s), (0, 4.2, 0), 90)
    cl, ch, cd = 6.4, 0.80, 0.40
    k.box(a, "body", (cl, cd, ch), (0, -cd / 2, 0), col="#f1f2ef", rough=0.4, **k.PL)
    cells = [(-cl / 2 + 0.4 + i * 0.8, 0.06 + 0.17 + j * 0.37) for i in range(8) for j in range(2)]
    k.plate(a, "holes", 1, 1, 0.004, y=-cd, shapes=[k.R(0.74, 0.33, p) for p in cells],
            col="#c9ccc8", rough=0.6, **k.PL)

    # ---- 복도 쪽 벽(y=W): 문 2(먼 쪽 문은 추정), 나무 격자 창 4, 창 아래 긴 탁자
    for i, x in enumerate((0.85, L - 0.85)):
        a = k.place(k.asm("Door%d" % i, s), (x, W, 0)); door(k, a)
    for i, x in enumerate((3.2, 5.9, 8.6, 11.3)):
        a = k.place(k.asm("CorrWin%d" % i, s), (x, W, 0))
        grid_window(k, a, 1.65, 1.30, 1.65, 2, 2, WOOD_D, "#2b3835", bar=0.07, mid=0.12)
        b = k.place(k.asm("Table%d" % i, s), (x, W - 0.33, 0))
        k.tx(k.box(b, "top", (1.80, 0.60, 0.03), (0, 0, 0.71), col="#d9b98a", rough=0.4, fin="WOOD"), "wood")
        k.part(b, "legs", [k.R(0.05, 0.05, (sx * 0.85, sy * 0.25)) for sx in (-1, 1) for sy in (-1, 1)], 0.71,
               loc=(0, 0, 0), col="#eceeea", rough=0.4, **k.PL)
    a = k.place(k.asm("Notice", s), (1.85, W, 0))
    k.plate(a, "sheet", 0.45, 0.32, 0.01, z=1.45, col="#f1efe9", rough=0.6, **k.PL)
    k.plate(a, "switch", 0.12, 0.20, 0.012, x=-0.40, z=1.25, col="#e9e9e4", rough=0.4, **k.PL)

    # ---- 바깥 창(y=0) 4조 + 먼 끝벽 창 1조: 흰 알루미늄 창(밤 유리) + 흰 롤 블라인드(반쯤 내림)
    spots = [((x, 0, 0), 180) for x in (2.5, 6.2, 9.9, 13.6)] + [((L, 4.5, 0), -90)]
    for i, (p, rz) in enumerate(spots):
        a = k.place(k.asm("OutWin%d" % i, s), p, rz)
        grid_window(k, a, 3.2, 1.50, 1.65, 4, 1, "#d9dcdc", "#1c2733", bar=0.05)
        k.tx(k.plate(a, "blind", 1, 1, 0.012, y=-0.06,
                     shapes=[k.R(1.57, 0.70, (-0.80, 2.05)), k.R(1.57, 0.70, (0.80, 2.05))],
                     col="#e7ece6", rough=0.8, fin="FABRIC"), "fabric")
        k.box(a, "sill", (3.2, 0.12, 0.03), (0, -0.06, 0.87), col="#e2e3e0", rough=0.4, **k.PL)

    # ---- 칸막이 책상 5줄(양면 7석씩 = 70석)
    f = k.asm("Carrels", s)
    for i, x in enumerate(ROW_XS):
        carrel_row(k, f, x, i)

    # ---- 카메라
    k.camera("Cam_Overview", (-5.0, -9.0, 15.0), (L / 2, W / 2, 0.5), 28)
    k.camera("Cam_t0270", (1.5, 7.7, 1.55), (12.0, 5.0, 1.1), 15)
    k.camera("Cam_t0288", (15.0, 7.6, 1.55), (3.0, 1.5, 1.1), 15)
    k.camera("Cam_t0300", (9.7, 7.5, 1.55), (2.0, 8.6, 1.2), 14)
