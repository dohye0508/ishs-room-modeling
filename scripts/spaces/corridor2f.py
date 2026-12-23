# 신관 2층 복도(연두색 허리띠, 3-3 / 3-2 / 3-1 교실 앞)와 동쪽 끝 홀
# X = 복도 길이 방향(서 0 -> 동 33), 교실 벽 = 북(y=W), 맞은편 벽 = 남(y=0)
START = (13.5, 1.35, -90)
WORLD = 0.25

L, W, HX, HS = 27.0, 2.7, 33.0, -2.0   # 복도 길이, 폭, 홀 동쪽 끝, 홀 남쪽 끝
LIME = "#b4dc4c"
WOOD, WOOD_D = "#c99a5a", "#a9783c"
GLASS_N, GLASS_ROOM = "#141c26", "#2b3a44"
STEEL = "#c4c7ca"


def grid(k, a, name, w, zs, ncol, bar, t, col, y=0.0, **kw):
    """격자 틀 한 부품: 바깥 사각형 + 칸마다 구멍."""
    shapes = [k.R(w, zs[-1] - zs[0], (0, (zs[0] + zs[-1]) / 2))]
    cw = (w - bar * (ncol + 1)) / ncol
    for i in range(len(zs) - 1):
        z0, z1 = zs[i] + bar / 2, zs[i + 1] - bar / 2
        if i == 0:
            z0 = zs[0] + bar
        if i == len(zs) - 2:
            z1 = zs[-1] - bar
        for c in range(ncol):
            cx = -w / 2 + bar + cw / 2 + c * (cw + bar)
            shapes.append(k.R(cw, z1 - z0, (cx, (z0 + z1) / 2)))
    return k.plate(a, name, 0, 0, t, y=y, shapes=shapes, col=col, **kw)


def door(k, a):
    """교실 문(닫힘) + 위 채광창. 벽면 부착, 원점 = 바닥 중심."""
    k.tx(k.plate(a, "frame", 0, 0, 0.05, col=WOOD_D, rough=0.5, fin="WOOD",
                 shapes=[k.R(1.14, 2.66, (0, 1.31)), k.R(1.0, 2.08, (0, 1.04)), k.R(1.0, 0.40, (0, 2.36))]), "wood")
    k.tx(k.plate(a, "leaf", 1.0, 2.08, 0.03, z=1.04, col=WOOD, rough=0.45, fin="WOOD"), "wood")
    k.plate(a, "slot", 0.46, 0.09, 0.004, y=-0.03, z=1.05, col="#0c0e10", rough=0.1, **k.PL)
    k.plate(a, "transom", 1.0, 0.40, 0.012, z=2.36, col=GLASS_ROOM, rough=0.08, **k.PL)
    k.box(a, "handle", (0.13, 0.05, 0.03), (0.40, -0.055, 1.0), col=STEEL, rough=0.2, **k.METAL)


def window(k, a, glass):
    """나무틀 격자 창 1.8 x 1.25 (2 x 2 칸)."""
    k.tx(grid(k, a, "frame", 1.8, [0.92, 1.55, 2.17], 2, 0.07, 0.05, WOOD_D, rough=0.5, fin="WOOD"), "wood")
    k.plate(a, "glass", 1.7, 1.2, 0.012, z=1.545, col=glass, rough=0.06, **k.PL)


def bench(k, a, w=1.8):
    """벽을 따라 놓인 긴 책상: 나무 상판 + 흰 다리."""
    k.tx(k.box(a, "top", (w, 0.45, 0.03), (0, -0.26, 0.70), col="#d2a878", rough=0.4, fin="WOOD"), "wood")
    lx = w / 2 - 0.06
    k.part(a, "legs", [k.R(0.04, 0.04, (sx * lx, -0.26 + sy * 0.18)) for sx in (-1, 1) for sy in (-1, 1)], 0.70,
           col="#ecece8", rough=0.4, **k.PL)


def sign(k, a, label):
    """돌출 명패."""
    k.box(a, "plate", (0.02, 0.32, 0.20), (0, -0.17, 2.12), col="#f4f4f0", **k.PL)
    k.box(a, "edge", (0.024, 0.03, 0.20), (0, -0.025, 2.12), col="#c22a35", **k.PL)
    for sx in (-1, 1):
        k.text(a, label, (sx * 0.012, -0.19, 2.22), 0.10, rot=(90, 0, sx * 90))


def board(k, a, w, h, z, rim, face):
    k.plate(a, "rim", w, h, 0.02, z=z, col=rim, rough=0.5, **k.PL)
    k.plate(a, "face", w - 0.12, h - 0.12, 0.004, y=-0.02, z=z, col=face, rough=0.6, **k.PL)


def hydrant(k, a):
    k.box(a, "box", (0.62, 0.05, 1.2), (0, -0.025, 0.25), col="#d9dad6", rough=0.4, **k.PL)
    k.plate(a, "door", 0.5, 0.75, 0.004, y=-0.05, z=0.68, col="#c9cbc7", rough=0.35, **k.PL)
    k.cyl(a, "lamp", 0.035, 0.03, (0, -0.08, 1.30), "Y", col="#d21f1f", emit=1.5, **k.PL)
    k.plate(a, "bell", 0.3, 0.14, 0.004, y=-0.05, z=1.30, col="#b81d1d", **k.PL)


def build(k):
    s = k.asm("Corridor")
    N = lambda name, x: k.place(k.asm(name, s), (x, W, 0), 0)        # 북벽(교실 쪽) 부착
    S = lambda name, x: k.place(k.asm(name, s), (x, 0, 0), 180)      # 남벽 부착

    # 바닥·천장
    k.tx(k.box(s, "floor", (L + 0.3, W + 0.3, 0.05), (L / 2 - 0.05, W / 2, -0.05), col="#dedcd3", rough=0.25, **k.PL),
         "terrazzo")
    k.tx(k.box(s, "floor_hall", (HX - L + 0.2, W - HS + 0.3, 0.05), ((L + HX) / 2 + 0.1, (W + HS) / 2, -0.05),
               col="#dedcd3", rough=0.25, **k.PL), "terrazzo")
    for x in (9.0, 18.0, 27.0):   # 교실 경계마다 짙은 타일 줄
        k.tx(k.box(s, "floor_strip", (0.3, W, 0.004), (x - 0.15, W / 2, 0), col="#6f716c", rough=0.3, **k.PL),
             "terrazzo_dark")
    c = k.asm("Ceiling")
    k.tx(k.box(c, "slab", (L + 0.3, W + 0.3, 0.04), (L / 2 - 0.05, W / 2, k.H), col="#f0efea", rough=0.9, **k.PL),
         "ceiling_tile")
    k.tx(k.box(c, "slab_hall", (HX - L + 0.2, W - HS + 0.3, 0.04), ((L + HX) / 2 + 0.1, (W + HS) / 2, k.H),
               col="#f0efea", rough=0.9, **k.PL), "ceiling_tile")

    # 벽
    band = (1.0, LIME)
    k.wall(s, "W_north", (0, W + 0.075), (HX + 0.15, W + 0.075), band=band, openings=[(31.9, 1.8, 0, 2.3)])
    k.wall(s, "W_south", (0, -0.075), (L, -0.075), band=band)
    k.wall(s, "W_west", (-0.075, W + 0.15), (-0.075, -0.15), band=band)
    k.wall(s, "W_jog", (L - 0.075, HS - 0.15), (L - 0.075, 0), band=band)
    # 계단 쪽 개구부: 밝은 판으로 막음(하늘색 허리띠가 보이는 옆 통로)
    k.box(s, "stair_block", (2.0, 0.04, 2.4), (31.9, W + 0.17, 0), col="#eef1f0", emit=0.5, **k.PL)
    k.box(s, "stair_band", (2.0, 0.02, 1.0), (31.9, W + 0.145, 0), col="#8fd0ea", emit=0.3, **k.PL)

    # 홀 남쪽 유리 칸막이 / 동쪽 유리문 (스테인리스 틀, 밤 유리)
    g = k.place(k.asm("GlassSouth", s), ((L + HX) / 2, HS, 0), 180)
    grid(k, g, "frame", HX - L, [0, 2.1, k.H], 5, 0.06, 0.06, STEEL, rough=0.25, **k.METAL)
    k.plate(g, "glass", HX - L + 0.4, k.H, 0.02, y=0.03, z=k.H / 2, col=GLASS_N, rough=0.05, **k.PL)
    k.plate(g, "film", HX - L - 0.3, 0.12, 0.002, y=-0.002, z=0.95, col="#1f3f8a", alpha=0.8, **k.PL)
    g = k.place(k.asm("GlassEast", s), (HX, (W + HS) / 2, 0), -90)
    grid(k, g, "frame", W - HS, [0, 2.15, k.H], 4, 0.07, 0.06, STEEL, rough=0.25, **k.METAL)
    k.plate(g, "glass", W - HS + 0.4, k.H, 0.02, y=0.03, z=k.H / 2, col=GLASS_N, rough=0.05, **k.PL)
    for sx in (-1, 1):
        k.cyl(g, "pull", 0.016, 0.9, (sx * 0.14, -0.10, 0.75), "Z", col="#e2e4e6", rough=0.1, **k.METAL)

    # 교실 3개 (서쪽부터 3-3, 3-2, 3-1): 앞문 - 창 2 - 뒷문
    for i, label in enumerate(("3-3", "3-2", "3-1")):
        x0 = i * 9.0
        for j, dx in enumerate((1.1, 7.9)):
            door(k, N("Door_%s_%d" % (label, j), x0 + dx))
        for j, dx in enumerate((3.3, 5.7)):
            window(k, N("Win_%s_%d" % (label, j), x0 + dx), GLASS_ROOM)
        sign(k, N("Sign_" + label, x0 + 0.35), label)
        bench(k, N("Bench_" + label, x0 + 4.5), 2.4)

    # 남쪽 벽: 창·문·게시판·긴 책상
    for j, x in enumerate((2.0, 4.6, 11.0, 13.4, 20.4, 23.0)):
        window(k, S("WinS_%d" % j, x), GLASS_N)
    for j, x in enumerate((7.0, 16.0, 25.3)):
        door(k, S("DoorS_%d" % j, x))
    for j, x in enumerate((8.7, 17.8)):
        board(k, S("BoardS_%d" % j, x), 1.6, 1.1, 1.6, "#e8943a", "#eef0ee")
    for j, (x, w) in enumerate(((3.3, 2.4), (12.2, 2.4), (21.7, 2.4))):
        bench(k, S("BenchS_%d" % j, x), w)

    # 서쪽 끝 벽: 회색 문과 소화전
    e = k.place(k.asm("WestEnd", s), (0, W / 2, 0), 90)
    k.plate(e, "door", 0.9, 2.1, 0.03, x=0.5, z=1.05, col="#e4e5e1", rough=0.4, **k.PL)
    hydrant(k, k.place(k.asm("HydrantW", s), (0, 0.45, 0), 90))

    # 홀 북쪽 벽: 주황 테두리 게시판, 회색 문, 소화전함
    board(k, N("BoardHall", 28.6), 2.6, 1.5, 1.65, "#f07a1c", "#dfe9f2")
    a = N("DoorHall", 30.45)
    k.plate(a, "leaf", 0.85, 2.05, 0.03, z=1.025, col="#d9dad6", rough=0.4, **k.PL)
    k.box(a, "handle", (0.12, 0.05, 0.03), (0.3, -0.055, 1.0), col=STEEL, **k.METAL)
    hydrant(k, k.place(k.asm("HydrantHall", s), (L, -1.0, 0), 90))
    bench(k, k.place(k.asm("BenchHall", s), (28.2, HS, 0), 180), 1.6)

    # 조명: 매입형 LED 평판등
    xs = [1.5 + 3.0 * i for i in range(9)]
    for i, x in enumerate(xs):
        k.box(c, "led_rim", (1.26, 0.34, 0.012), (x, W / 2, k.H - 0.012), col="#e6e7e4", **k.PL)
        k.box(c, "led", (1.2, 0.28, 0.004), (x, W / 2, k.H - 0.016), col="#ffffff", emit=3.0, **k.PL)
        k.area("L%d" % i, (x, W / 2, k.H - 0.1), 55, 1.0)
    for i, (x, y) in enumerate(((28.6, 0.3), (31.4, 0.3))):
        k.box(c, "led_rim", (1.26, 0.34, 0.012), (x, y, k.H - 0.012), col="#e6e7e4", **k.PL)
        k.box(c, "led", (1.2, 0.28, 0.004), (x, y, k.H - 0.016), col="#ffffff", emit=3.0, **k.PL)
        k.area("LH%d" % i, (x, y, k.H - 0.1), 95, 1.2)

    # 카메라
    k.camera("Cam_Overview", (16.5, -15, 22), (16.5, 0.6, 0), 28)
    k.camera("Cam_West", (6.5, 1.5, 1.55), (0, 1.2, 1.3), 15)        # t0246: 복도 끝 문·소화전 쪽
    k.camera("Cam_3_3", (3.0, 0.9, 1.55), (14, 1.9, 1.3), 15)        # t0318
    k.camera("Cam_3_2", (11.5, 1.0, 1.55), (27, 1.6, 1.3), 15)       # t0348
    k.camera("Cam_Hall", (31.6, 0.2, 1.55), (20, 1.5, 1.3), 15)      # t0444
    k.camera("Cam_HallGlass", (27.6, 1.6, 1.55), (33, -0.8, 1.3), 15)
