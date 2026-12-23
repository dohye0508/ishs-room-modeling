# 신관 3층 복도(분홍색 허리띠): 동쪽 엘리베이터 홀에서 서쪽 복도 끝까지
# X = 복도 길이 방향(서 0 -> 동 42), 북벽 y=W, 남벽 y=0. 홀은 x 36~42, 남쪽으로 y=HS 까지 넓어진다.
START = (38.5, 0.6, 90)
WORLD = 0.25

L, W, HX, HS = 36.0, 2.7, 42.0, -2.0
PINK = "#efcdbf"
WOOD, WOOD_D = "#c99a5a", "#a9783c"
GLASS_N, GLASS_ROOM = "#141c26", "#9fb4b8"
STEEL = "#c4c7ca"
DARK = "#4a5058"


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
    """외여닫이 문(닫힘) + 위 채광창. 벽면 부착, 원점 = 바닥 중심."""
    k.tx(k.plate(a, "frame", 0, 0, 0.05, col=WOOD_D, rough=0.5, fin="WOOD",
                 shapes=[k.R(1.14, 2.66, (0, 1.31)), k.R(1.0, 2.08, (0, 1.04)), k.R(1.0, 0.40, (0, 2.36))]), "wood")
    k.tx(k.plate(a, "leaf", 1.0, 2.08, 0.03, z=1.04, col=WOOD, rough=0.45, fin="WOOD"), "wood")
    k.plate(a, "slot", 0.46, 0.09, 0.004, y=-0.03, z=1.25, col="#0c0e10", rough=0.1, **k.PL)
    k.plate(a, "transom", 1.0, 0.40, 0.012, z=2.36, col=GLASS_N, rough=0.08, **k.PL)
    k.box(a, "handle", (0.13, 0.05, 0.03), (0.40, -0.055, 1.0), col=STEEL, rough=0.2, **k.METAL)


def door2(k, a):
    """쌍여닫이 문(닫힘) + 위 채광창."""
    k.tx(k.plate(a, "frame", 0, 0, 0.05, col=WOOD_D, rough=0.5, fin="WOOD",
                 shapes=[k.R(1.94, 2.66, (0, 1.31)), k.R(1.8, 2.08, (0, 1.04)), k.R(1.8, 0.40, (0, 2.36))]), "wood")
    for sx in (-1, 1):
        k.tx(k.plate(a, "leaf", 0.895, 2.08, 0.03, x=sx * 0.4525, z=1.04, col=WOOD, rough=0.45, fin="WOOD"), "wood")
        k.plate(a, "slot", 0.40, 0.09, 0.004, x=sx * 0.45, y=-0.03, z=1.25, col="#dfe6e4", rough=0.1, **k.PL)
        k.box(a, "handle", (0.03, 0.05, 0.14), (sx * 0.09, -0.055, 0.95), col=STEEL, rough=0.2, **k.METAL)
    k.plate(a, "transom", 1.8, 0.40, 0.012, z=2.36, col=GLASS_N, rough=0.08, **k.PL)


def window(k, a):
    """나무틀 격자 창 1.8 x 1.25 (2 x 2 칸), 반투명 유리."""
    k.tx(grid(k, a, "frame", 1.8, [0.92, 1.55, 2.17], 2, 0.07, 0.05, WOOD_D, rough=0.5, fin="WOOD"), "wood")
    k.plate(a, "glass", 1.7, 1.2, 0.012, z=1.545, col=GLASS_ROOM, rough=0.35, **k.PL)


def sign(k, a):
    """돌출 명패(글씨 없음): 흰 판 + 빨간 테두리."""
    k.box(a, "plate", (0.02, 0.32, 0.20), (0, -0.17, 2.12), col="#f4f4f0", **k.PL)
    k.box(a, "edge", (0.024, 0.03, 0.20), (0, -0.025, 2.12), col="#c22a35", **k.PL)
    k.box(a, "top", (0.024, 0.32, 0.025), (0, -0.17, 2.32), col="#c22a35", **k.PL)


def hydrant(k, a):
    k.box(a, "box", (0.62, 0.05, 1.2), (0, -0.025, 0.25), col="#b9bbb8", rough=0.4, **k.PL)
    k.plate(a, "door", 0.5, 0.75, 0.004, y=-0.05, z=0.68, col="#a9aba8", rough=0.35, **k.PL)
    k.cyl(a, "lamp", 0.035, 0.03, (0, -0.08, 1.30), "Y", col="#d21f1f", emit=1.5, **k.PL)
    k.plate(a, "bell", 0.3, 0.14, 0.004, y=-0.05, z=1.30, col="#b81d1d", **k.PL)


def elevator(k, a):
    """엘리베이터(닫힘) + 호출 버튼 + 층 안내판(글씨 없음)."""
    k.plate(a, "frame", 0, 0, 0.05, col=STEEL, rough=0.25,
            shapes=[k.R(1.3, 2.29, (0, 1.125)), k.R(1.0, 2.1, (0, 1.05))], **k.METAL)
    for sx in (-1, 1):
        k.plate(a, "leaf", 0.495, 2.1, 0.02, x=sx * 0.25, z=1.05, col="#aeb2b5", rough=0.3, **k.METAL)
    k.plate(a, "indicator", 0.3, 0.1, 0.01, y=-0.05, z=2.18, col="#101418", emit=0.3, **k.PL)
    k.plate(a, "call", 0.1, 0.28, 0.012, x=0.85, z=1.15, col=STEEL, rough=0.25, **k.METAL)
    k.cyl(a, "btn", 0.02, 0.006, (0.85, -0.018, 1.18), "Y", col="#f2c14a", emit=0.8, **k.PL)
    k.plate(a, "guide", 0.55, 1.0, 0.02, x=-1.15, z=1.6, col="#2b2f36", rough=0.4, **k.PL)
    for i in range(4):
        k.plate(a, "guide_row", 0.47, 0.18, 0.004, x=-1.15, y=-0.02, z=1.95 - i * 0.23, col="#e9ebea", **k.PL)


def build(k):
    s = k.asm("Corridor")
    N = lambda name, x: k.place(k.asm(name, s), (x, W, 0), 0)        # 북벽 부착
    S = lambda name, x: k.place(k.asm(name, s), (x, 0, 0), 180)      # 남벽 부착

    # 바닥·천장
    fl = dict(col="#e4e2da", rough=0.15, **k.PL)
    k.tx(k.box(s, "floor", (L + 0.3, W + 0.3, 0.05), (L / 2 - 0.05, W / 2, -0.05), **fl), "terrazzo")
    k.tx(k.box(s, "floor_hall", (HX - L + 0.2, W - HS + 0.3, 0.05), ((L + HX) / 2 + 0.1, (W + HS) / 2, -0.05), **fl),
         "terrazzo")
    for i in range(1, 7):         # 6 m 마다 짙은 회색 띠
        k.tx(k.box(s, "floor_strip", (0.3, W, 0.004), (i * 6.0 - 0.15, W / 2, 0), col="#6f716c", rough=0.3, **k.PL),
             "terrazzo_dark")
    k.tx(k.box(s, "floor_strip_hall", (HX - L, 0.3, 0.004), ((L + HX) / 2, -0.3, 0), col="#6f716c", rough=0.3, **k.PL),
         "terrazzo_dark")
    c = k.asm("Ceiling")
    cl = dict(col="#f0efea", rough=0.9, **k.PL)
    k.tx(k.box(c, "slab", (L + 0.3, W + 0.3, 0.04), (L / 2 - 0.05, W / 2, k.H), **cl), "ceiling_tile")
    k.tx(k.box(c, "slab_hall", (HX - L + 0.2, W - HS + 0.3, 0.04), ((L + HX) / 2 + 0.1, (W + HS) / 2, k.H), **cl),
         "ceiling_tile")

    # 벽
    band = (1.0, PINK)
    k.wall(s, "W_north", (0, W + 0.075), (HX + 0.15, W + 0.075), band=band)
    k.wall(s, "W_south", (0, -0.075), (L, -0.075), band=band)
    k.wall(s, "W_west", (-0.075, W + 0.15), (-0.075, -0.15), band=band)
    k.wall(s, "W_jog", (L - 0.075, HS - 0.15), (L - 0.075, 0), band=band)
    k.wall(s, "W_hall_south", (L - 0.15, HS - 0.075), (HX + 0.15, HS - 0.075), band=band)
    k.wall(s, "W_east", (HX + 0.075, W + 0.15), (HX + 0.075, HS - 0.15), band=band, openings=[(1.5, 2.2, 0, 2.3)])
    # 동쪽 개구부(하늘색 허리띠의 옆 복도로 이어짐): 밝은 판으로 막음
    k.box(s, "east_block", (0.04, 2.4, 2.4), (HX + 0.17, 1.35, 0), col="#eef1f0", emit=0.5, **k.PL)
    k.box(s, "east_band", (0.02, 2.4, 1.0), (HX + 0.145, 1.35, 0), col="#8fd0ea", emit=0.3, **k.PL)
    k.box(c, "exit_sign", (0.04, 0.36, 0.16), (HX - 0.3, 1.35, k.H - 0.2), col="#2fae62", emit=2.0, **k.PL)

    # 홀 남쪽 벽: 긴 띠창(어두운 틀, 위 큰 칸 + 아래 작은 칸) + 흰 수납장
    g = k.place(k.asm("StripWindow", s), ((L + HX) / 2 + 0.2, HS, 0), 180)
    grid(k, g, "frame", 5.2, [1.0, 1.42, 2.3], 6, 0.06, 0.06, DARK, rough=0.4, **k.PL)
    k.plate(g, "glass", 5.1, 1.28, 0.012, z=1.65, col=GLASS_N, rough=0.05, **k.PL)
    k.box(g, "sill", (5.3, 0.10, 0.04), (0, -0.05, 0.96), col="#2a2d31", rough=0.4, **k.PL)
    for i in range(4):
        cx = -1.8 + i * 1.2
        k.box(g, "cabinet", (1.18, 0.40, 0.85), (cx, -0.20, 0.05), col="#f1f1ee", rough=0.4, **k.PL)
        k.box(g, "cab_gap", (0.01, 0.005, 0.78), (cx, -0.402, 0.08), col="#8d8f8c", **k.PL)
    k.box(g, "cab_plinth", (4.78, 0.36, 0.05), (0, -0.20, 0), col="#3a3c3e", **k.PL)

    # 홀 북쪽 벽: 엘리베이터 + 층 안내판, 소화전함 / 꺾인 벽: 회색 문
    elevator(k, N("Elevator", 39.0))
    hydrant(k, N("HydrantHall", 41.0))
    a = k.place(k.asm("DoorJog", s), (L, -1.0, 0), -90)
    k.plate(a, "leaf", 0.85, 2.05, 0.03, z=1.025, col="#d9dad6", rough=0.4, **k.PL)
    k.box(a, "handle", (0.12, 0.05, 0.03), (0.3, -0.055, 1.0), col=STEEL, **k.METAL)

    # 북벽: 9 m 단위 4칸 (문 - 창 2 - 문), 둘째 칸 앞문은 쌍여닫이
    for i in range(4):
        x0 = i * 9.0
        for j, dx in enumerate((1.2, 7.8)):
            a = N("DoorN_%d_%d" % (i, j), x0 + dx)
            (door2 if (i, j) == (1, 0) else door)(k, a)
        for j, dx in enumerate((3.4, 5.6)):
            window(k, N("WinN_%d_%d" % (i, j), x0 + dx))
        sign(k, N("SignN_%d" % i, x0 + (2.35 if i == 1 else 1.95)))

    # 남벽: 창 2 - 문 반복, 셋째 문은 쌍여닫이
    for i in range(4):
        x0 = i * 9.0
        for j, dx in enumerate((2.2, 4.4)):
            window(k, S("WinS_%d_%d" % (i, j), x0 + dx))
        a = S("DoorS_%d" % i, x0 + 6.8)
        (door2 if i == 2 else door)(k, a)
        sign(k, S("SignS_%d" % i, x0 + (5.65 if i == 2 else 6.05)))
    # 노란 안내문(글씨 없음, 색 줄만), 스위치판, 유도등
    a = S("Notice", 26.6)
    k.plate(a, "sheet", 0.6, 0.6, 0.006, z=1.45, col="#f1c21b", rough=0.5, fillet=0.0, **k.PL)
    k.plate(a, "line1", 0.42, 0.05, 0.002, y=-0.006, z=1.58, col="#3a3a2a", **k.PL)
    k.plate(a, "line2", 0.34, 0.04, 0.002, y=-0.006, z=1.36, col="#c2362b", **k.PL)
    for j, x in enumerate((8.2, 17.2, 35.0)):
        k.plate(S("Switch_%d" % j, x), "plate", 0.09, 0.2, 0.01, z=1.2, col="#b9bbb8", rough=0.4, **k.PL)
    k.plate(S("ExitLow", 30.2), "lamp", 0.3, 0.12, 0.02, z=0.3, col="#e8f3ec", emit=1.0, **k.PL)

    # 서쪽 끝 벽: 회색 문과 소화전
    e = k.place(k.asm("WestEnd", s), (0, W / 2, 0), 90)
    k.plate(e, "door", 0.9, 2.1, 0.03, x=0.5, z=1.05, col="#e4e5e1", rough=0.4, **k.PL)
    hydrant(k, k.place(k.asm("HydrantW", s), (0, 0.45, 0), 90))

    # 조명: 매입형 LED 평판등
    for i in range(12):
        x = 1.5 + 3.0 * i
        k.box(c, "led_rim", (1.26, 0.34, 0.012), (x, W / 2, k.H - 0.012), col="#e6e7e4", **k.PL)
        k.box(c, "led", (1.2, 0.28, 0.004), (x, W / 2, k.H - 0.016), col="#ffffff", emit=3.0, **k.PL)
        k.area("L%d" % i, (x, W / 2, k.H - 0.1), 55, 1.0)
    for i, (x, y) in enumerate(((37.5, 0.3), (40.5, 0.3))):
        k.box(c, "led_rim", (1.26, 0.34, 0.012), (x, y, k.H - 0.012), col="#e6e7e4", **k.PL)
        k.box(c, "led", (1.2, 0.28, 0.004), (x, y, k.H - 0.016), col="#ffffff", emit=3.0, **k.PL)
        k.area("LH%d" % i, (x, y, k.H - 0.1), 95, 1.2)

    # 카메라
    k.camera("Cam_Overview", (21, -19, 27), (21, 0.6, 0), 28)
    k.camera("Cam_East", (33.0, 1.3, 1.55), (20, 1.5, 1.3), 15)       # t0594: 홀을 막 지나 복도 서쪽을 봄
    k.camera("Cam_Mid", (22.0, 1.2, 1.55), (8, 1.6, 1.3), 15)         # t0606: 복도 중간
    k.camera("Cam_Double", (12.5, 0.9, 1.55), (9.5, 2.7, 1.4), 15)    # t0756: 쌍여닫이 문 앞
    k.camera("Cam_Hall", (36.5, 1.6, 1.55), (41.5, -1.2, 1.3), 15)    # t0588: 엘리베이터 홀·띠창
