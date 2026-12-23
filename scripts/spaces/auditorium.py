"""신관 1층 강당. 원점 = 무대 쪽(앞) 왼쪽 모서리, +Y = 뒤(출입문), 앞 바닥 z=0."""
W, D, CH = 20.0, 24.0, 4.4
ROW0, PITCH, RISE, FLAT_ROWS, NROWS = 8.5, 0.95, 0.12, 4, 14
TOP = RISE * (NROWS - FLAT_ROWS)          # 뒤 평단 높이 1.2
WALL, FLOOR, CEIL = "#93a5bf", "#465264", "#7a6577"
RED, WOOD, CURT, STAGE = "#a3213a", "#7a3322", "#8f1f38", "#d9c09c"
BLOCKS = [(1.3, 7), (7.0, 11), (14.85, 7)]  # (왼쪽 끝 x, 좌석 수), 좌석 폭 0.55
SW = 0.55
LEDS = [(x, 5.9 + 3.3 * j) for x in (2.2, 6.1, 10.0, 13.9, 17.8) for j in range(6)]
START = (10.0, 6.2, 0)
WORLD = 0.25


def tier_z(y):
    n = int((y - (ROW0 - 0.1)) // PITCH) - (FLAT_ROWS - 1)
    return RISE * max(0, min(NROWS - FLAT_ROWS, n))


def seat_row(k, a, x0, n, y, z):
    xs = [x0 + SW * (i + 0.5) for i in range(n)]
    k.tx(k.part(a, "backs", [k.R(0.49, 0.62, (x, 0.66)) for x in xs], 0.1, loc=(0, y + 0.58, z), plane="XZ",
                col=RED, rough=0.9, fin="FABRIC"), "fabric")
    k.tx(k.part(a, "shell", [k.R(0.5, 0.66, (x, 0.65)) for x in xs], 0.025, loc=(0, y + 0.68, z), plane="XZ",
                col=WOOD, rough=0.4, fin="WOOD"), "wood")                    # 뒤에서 보면 나무 등판
    k.part(a, "cush", [k.R(0.47, 0.46, (x, y + 0.34)) for x in xs], 0.12, loc=(0, 0, z + 0.36),
           col=RED, rough=0.9, fin="FABRIC")
    k.part(a, "sides", [k.R(0.055, 0.56, (x0 + SW * i, y + 0.42)) for i in range(n + 1)], 0.6, loc=(0, 0, z),
           col=WOOD, rough=0.4, fin="WOOD")


def curtain(k, a, w, h, ztop):
    k.tx(k.plate(a, "cloth", w, h, 0.1, z=ztop - h / 2, col=CURT, rough=0.9, fin="FABRIC"), "fabric")
    n = int(w / 0.22)
    k.part(a, "folds", [k.R(0.1, 0.06, (-w / 2 + 0.11 + 0.22 * i, -0.13)) for i in range(n)], h,
           loc=(0, 0, ztop - h), col="#7d1a31", rough=0.9, fin="FABRIC")
    k.plate(a, "valance", w + 0.2, 0.3, 0.2, z=ztop + 0.1, col=CURT, rough=0.9, fin="FABRIC")
    k.plate(a, "gold", w + 0.2, 0.04, 0.21, z=ztop - 0.05, col="#d8a820", rough=0.5, **k.PL)


def build(k):
    s = k.asm("Auditorium")
    # 바닥과 객석 단
    k.tx(k.box(s, "floor", (W, D, 0.05), (W / 2, D / 2, -0.05), col=FLOOR, rough=0.5, **k.PL), "vinyl")
    for n in range(1, NROWS - FLAT_ROWS + 1):
        y0 = ROW0 - 0.1 + PITCH * (n + FLAT_ROWS - 1)
        y1 = D if n == NROWS - FLAT_ROWS else y0 + PITCH + 0.02          # 뒤쪽은 윗단에 가려지므로 한 단 깊이만
        k.tx(k.box(s, "tier", (W - 0.15, y1 - y0, RISE), (W / 2, (y0 + y1) / 2, RISE * (n - 1)),
                   col=FLOOR, rough=0.5, **k.PL), "vinyl")
        k.box(s, "nosing", (W - 0.15, 0.04, 0.012), (W / 2, y0 + 0.02, RISE * n), col="#9aa0a8", **k.METAL)
    # 벽
    for nm, p0, p1 in [("W_front", (0, 0), (W, 0)), ("W_east", (W, 0), (W, D)),
                       ("W_back", (W, D), (0, D)), ("W_west", (0, D), (0, 0))]:
        k.wall(s, nm, p0, p1, h=CH, col=WALL)
    # 벽 패널 줄눈(밝은 띠)
    for z in (1.3, 2.6):
        k.box(s, "seam", (W - 0.2, 0.01, 0.025), (W / 2, D - 0.08, TOP + z), col="#c3cbd8", **k.PL)
    for x in (0.079, W - 0.079):
        for z in (1.1, 2.2, 3.3):
            k.box(s, "seam", (0.008, D - 0.2, 0.022), (x, D / 2, z), col="#c3cbd8", **k.PL)
        for i in range(9):
            k.box(s, "seam", (0.008, 0.022, CH), (x, 2.4 + 2.4 * i, 0), col="#c3cbd8", **k.PL)
    for z in (1.7, 2.8):
        k.box(s, "seam", (W - 0.2, 0.008, 0.022), (W / 2, 0.079, z), col="#c3cbd8", **k.PL)
    for i in range(7):
        k.box(s, "seam", (0.022, 0.008, CH), (2.8 + 2.4 * i, 0.079, 0), col="#c3cbd8", **k.PL)
    # 천장
    c = k.asm("Ceiling")
    k.tx(k.box(c, "slab", (W, D, 0.05), (W / 2, D / 2, CH), col=CEIL, rough=0.9, **k.PL), "ceiling_tile")
    for x, y in LEDS:                                          # 0.3x1.2 매입등, 모두 같은 방향
        k.box(c, "led_rim", (0.35, 1.25, 0.014), (x, y, CH - 0.014), col="#d9dcdd", **k.PL)
        k.box(c, "led", (0.3, 1.2, 0.006), (x, y, CH - 0.019), col="#ffffff", emit=3.0, **k.PL)
    for x in (5.0, 10.0, 15.0):
        for y in (7.0, 12.0, 17.0, 22.0):
            k.area("L", (x, y, CH - 0.1), 330, 3.0)
    for x in (6.0, 14.0):
        k.area("LS", (x, 2.2, CH - 0.1), 260, 2.5)
    # 무대
    k.tx(k.box(s, "stage", (14.0, 3.9, 0.6), (W / 2, 0.075 + 1.95, 0), col=STAGE, rough=0.35, fin="WOOD"), "wood")
    k.box(s, "stage_edge", (14.04, 0.05, 0.08), (W / 2, 4.0, 0.53), col="#a9814f", rough=0.4, fin="WOOD")
    for sx, d in ((3.0, -1), (17.0, 1)):                      # 옆에서 오르는 두 단
        for w, h in ((0.8, 0.2), (0.4, 0.4)):
            k.tx(k.box(s, "stage_step", (w, 1.2, h - (0.2 if h > .3 else 0)), (sx + d * w / 2, 3.0, 0.2 if h > .3 else 0), col=STAGE, rough=0.35, fin="WOOD"), "wood")
    k.box(s, "beam", (W - 0.15, 0.35, 0.8), (W / 2, 4.1, CH - 0.8), col="#20232b", rough=0.6, **k.PL)
    k.box(s, "led_band", (9.0, 0.03, 0.5), (W / 2, 4.29, CH - 0.68), col="#2a8cf0", emit=2.5, **k.PL)
    f = k.place(k.asm("Front", s), (W / 2, 0.075, 0), 180)
    k.plate(f, "screen", 4.6, 2.8, 0.03, z=2.5, col="#f4f6f8", emit=0.7, **k.PL)
    k.plate(f, "screen_case", 4.8, 0.12, 0.08, z=3.98, col="#e6e6e6", **k.PL)
    k.plate(f, "monitor", 1.5, 0.85, 0.05, x=-8.6, z=1.9, col="#dfe6f2", emit=0.5, **k.PL)
    k.plate(f, "monitor_b", 1.56, 0.91, 0.04, x=-8.6, z=1.9, col="#101114", **k.PL)
    # 조정실 창(나무틀) — 무대 옆 앞벽
    k.plate(f, "ctl_frame", 1.7, 1.2, 0.07, x=8.6, z=1.7, shapes=[k.R(1.7, 1.2), k.R(1.5, 1.0)],
            col="#b98a52", rough=0.4, fin="WOOD")
    k.plate(f, "ctl_mull", 0.06, 1.0, 0.06, x=8.6, z=1.7, col="#b98a52", rough=0.4, fin="WOOD")
    k.plate(f, "ctl_glass", 1.5, 1.0, 0.02, x=8.6, z=1.7, col="#1c2733", rough=0.1, **k.PL)
    # 연단
    k.box(s, "podium", (0.7, 0.5, 1.1), (14.6, 2.9, 0.6), col="#8b9098", rough=0.4, **k.PL)
    k.box(s, "podium_top", (0.8, 0.6, 0.04), (14.6, 2.9, 1.7), col="#d9d9d6", **k.PL)
    # 옆벽 흰 쌍여닫이문(서쪽 앞) + 모니터(동쪽)
    d = k.place(k.asm("SideDoor", s), (0.075, 6.0, 0), 90)
    k.plate(d, "frame", 1.9, 2.15, 0.04, z=1.075, col="#b98a52", fin="WOOD")
    k.tx(k.plate(d, "leafL", 0.86, 2.05, 0.05, x=-0.44, z=1.03, col="#ecebe6", **k.PL), "paint")
    k.tx(k.plate(d, "leafR", 0.86, 2.05, 0.05, x=0.44, z=1.03, col="#ecebe6", **k.PL), "paint")
    m = k.place(k.asm("SideMon", s), (W - 0.075, 6.0, 0), -90)
    k.plate(m, "tv", 1.5, 0.85, 0.05, z=2.0, col="#0c0d10", rough=0.15, **k.PL)
    # 좌석
    seats = k.asm("Seats", s)
    for r in range(NROWS):
        y = ROW0 + PITCH * r
        z = RISE * max(0, r - FLAT_ROWS + 1)
        for x0, n in BLOCKS:
            seat_row(k, seats, x0, n, y, z)
    # 기둥
    for x in (5.78, 14.22):
        for y in (9.3, 17.9):
            k.tx(k.box(s, "column", (0.6, 0.6, CH), (x, y, 0), col="#a9b6c9", rough=0.7, **k.PL), "paint")
    # 옆벽 커튼
    for y in (8.0, 12.0, 16.0, 20.0):
        zb = tier_z(y + 1.3) + 1.0
        ztop = CH - 0.45
        a = k.place(k.asm("CurtainW", s), (0.075, y, 0), 90); curtain(k, a, 2.8, ztop - zb, ztop)
        a = k.place(k.asm("CurtainE", s), (W - 0.075, y, 0), -90); curtain(k, a, 2.8, ztop - zb, ztop)
    # 뒷벽 누빔 쌍여닫이문
    for x in (4.6, 7.0, 13.0, 15.4):
        a = k.place(k.asm("Door", s), (x, D - 0.075, TOP)); k.padded_door(a)
        k.plate(k.place(k.asm("Exit", s), (x, D - 0.075, TOP)), "exit", 0.36, 0.14, 0.03, z=2.5,
                col="#2fae5a", emit=0.8, **k.PL)
    # 카메라
    k.camera("Cam_Overview", (-7, -9, 24), (10, 12, 0), 28)
    k.camera("Cam_t0036", (1.6, 21.0, TOP + 1.55), (14, 2, 1.2), 15)
    k.camera("Cam_t0054", (10.5, 6.2, 1.55), (10, 20, 1.7), 15)
    k.camera("Cam_t0060", (8.0, 7.2, 1.55), (13, 1, 1.6), 15)
    k.camera("Cam_t0096", (11.5, 19.6, tier_z(19.6) + 1.55), (9, 24, TOP + 1.3), 15)
