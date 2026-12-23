# 신관 3층 강의실(곡선형 흰 책상). 원점 = 앞벽(흰 수납장·화이트보드)·바깥 창 쪽 모서리.
# X = 앞(0, 흰 패널 벽·교탁) -> 뒤(L, 민트 벽의 큰 화이트보드), Y = 바깥 창·커튼(0) -> 복도 쪽 벽(W, 실험대·개수대·문).
L, W = 10.5, 9.0
MINT = "#c9efe2"
WOOD, WOOD_D = "#c79a5b", "#a97d44"
GRAY = "#9a9da0"
DESK_W = "#f1f1ee"
START = (1.3, 7.7, -110)
WORLD = 0.3


def curved_desk(k, parent, x, y, i):
    """부채꼴 책상(상판 3조각) + 의자 2개. 부품 10개. 학생은 -X(앞)를 본다. 로컬: 의자는 +Y."""
    a = k.place(k.asm("Desk%02d" % i, parent), (x, y, 0), -90)
    for nm, cx, cy, rz in (("c", 0, 0, 0), ("r", 0.555, 0.058, 12), ("l", -0.555, 0.058, -12)):
        k.tx(k.box(a, "top_" + nm, (0.60, 0.50, 0.03), (cx, cy, 0.71 + (0.002 if rz else 0)), rot=(0, 0, rz), col=DESK_W, rough=0.35,
                   **k.PL), "plastic")
        k.box(a, "apron_" + nm, (0.58, 0.02, 0.46), (cx, cy - 0.20, 0.24), rot=(0, 0, rz), col="#e9e9e5",
              rough=0.45, **k.PL)
    k.part(a, "ends", [k.R(0.03, 0.42, (-0.81, 0.11)), k.R(0.03, 0.42, (0.81, 0.11))], 0.71, loc=(0, 0, 0),
           col="#e9e9e5", rough=0.45, **k.PL)
    cs = (-0.38, 0.38)
    k.part(a, "seats", [k.R(0.42, 0.40, (cx, 0.60)) for cx in cs], 0.035, loc=(0, 0, 0.42), col=k.GREEN_CHAIR,
           rough=0.45, **k.PL)
    k.part(a, "backs", [k.R(0.40, 0.03, (cx, 0.81)) for cx in cs], 0.36, loc=(0, 0, 0.46), col=k.GREEN_CHAIR,
           rough=0.45, **k.PL)
    k.part(a, "legs", [k.R(0.022, 0.022, (cx + sx * 0.18, 0.60 + sy * 0.17)) for cx in cs for sx in (-1, 1)
                       for sy in (-1, 1)], 0.42, loc=(0, 0, 0), col=GRAY, **k.METAL)
    return a


def grid_window(k, a, w, h, zc, cols, rows, frame, glass, bar=0.06, fin="WOOD"):
    """벽 부착 격자 창(부품 2개). 원점 = 벽면 바닥 중심, 앞 -Y."""
    cw = (w - bar * (cols + 1)) / cols
    ch = (h - bar * (rows + 1)) / rows
    holes = [k.R(cw, ch, (-w / 2 + bar + cw / 2 + i * (cw + bar), -h / 2 + bar + ch / 2 + j * (ch + bar)))
             for i in range(cols) for j in range(rows)]
    k.plate(a, "glass", w - 0.02, h - 0.02, 0.012, z=zc, col=glass, rough=0.08, **k.PL)
    k.plate(a, "frame", w, h, 0.05, z=zc, shapes=[k.R(w, h)] + holes, col=frame, rough=0.5, fin=fin)


def door(k, a):
    """닫힌 나무 외여닫이문 + 위 채광창(부품 5개). 원점 = 벽면 바닥 중심, 앞 -Y."""
    k.plate(a, "frame", 1.08, 2.62, 0.06, z=1.31,
            shapes=[k.R(1.08, 2.62), k.R(0.92, 2.06, (0, -1.31 + 1.05)), k.R(0.92, 0.40, (0, -1.31 + 2.36))],
            col=WOOD_D, rough=0.5, fin="WOOD")
    k.tx(k.plate(a, "leaf", 0.93, 2.07, 0.04, z=1.05, col=WOOD, rough=0.45, fin="WOOD"), "wood")
    k.plate(a, "transom", 0.93, 0.41, 0.015, z=2.36, col="#27312f", rough=0.1, **k.PL)
    k.plate(a, "slot", 0.34, 0.09, 0.004, x=0.0, z=1.45, y=-0.04, col="#dfe6e4", rough=0.2, **k.PL)
    k.box(a, "handle", (0.03, 0.05, 0.16), (-0.38, -0.065, 0.95), col=k.CHROME, **k.METAL)


def whiteboard(k, a, w, h, zc):
    k.plate(a, "frame", w + 0.10, h + 0.10, 0.03, z=zc, col=k.ALU, **k.METAL)
    k.plate(a, "board", w, h, 0.036, z=zc, col="#f4f5f3", rough=0.15, **k.PL)
    k.box(a, "tray", (w, 0.08, 0.02), (0, -0.07, zc - h / 2 - 0.07), col=k.ALU, **k.METAL)


def build(k):
    H = k.H
    s = k.asm("Room")
    k.tx(k.box(s, "floor", (L + 0.3, W + 0.3, 0.05), (L / 2, W / 2, -0.05), col="#e3e2da", rough=0.25, **k.PL),
         "terrazzo")
    t = 0.075
    k.wall(s, "W_front", (-t, W + 0.15), (-t, -0.15), col="#f1f1ee")
    k.wall(s, "W_window", (-0.15, -t), (L + 0.15, -t), col=MINT)
    k.wall(s, "W_back", (L + t, -0.15), (L + t, W + 0.15), col=MINT)
    k.wall(s, "W_corr", (L + 0.15, W + t), (-0.15, W + t), col=MINT)

    # ---- 천장: 텍스, LED 12, 에어컨 2, 프로젝터
    c = k.asm("Ceiling")
    k.tx(k.box(c, "slab", (L + 0.3, W + 0.3, 0.04), (L / 2, W / 2, H), col="#f1f0ec", rough=0.9, **k.PL),
         "ceiling_tile")
    n = 0
    for x in (1.5, 4.0, 6.5, 9.0):
        for y in (1.5, 4.5, 7.5):
            n += 1
            a = k.place(k.asm("LED%d" % n, c), (x, y, H))
            k.box(a, "body", (1.24, 0.34, 0.02), (0, 0, -0.02), col="#e4e5e3", **k.PL)
            k.box(a, "lens", (1.18, 0.28, 0.003), (0, 0, -0.023), col="#ffffff", emit=3.0, **k.PL)
            k.area("L%d" % n, (x, y, H - 0.1), 55, 1.0)
    for i, (x, y) in enumerate(((2.75, 6.0), (7.75, 3.0))):
        a = k.place(k.asm("AC%d" % i, c), (x, y, H)); k.ac_cassette(a)
    a = k.place(k.asm("Projector", c), (3.4, 4.5, H))
    k.cyl(a, "pole", 0.02, 0.22, (0, 0, -0.22), "Z", col="#d8d8d6", **k.METAL)
    k.box(a, "body", (0.30, 0.36, 0.11), (0, 0, -0.33), col="#f2f2ef", rough=0.4, **k.PL)
    k.cyl(a, "lens", 0.035, 0.02, (-0.17, 0.08, -0.275), "X", col="#16181a", rough=0.1, **k.PL)

    # ---- 앞벽(x=0): 흰 패널 벽, 화이트보드, 낮은 흰 수납장, 스피커, 스크린 케이스
    a = k.place(k.asm("FrontBoard", s), (0, 4.6, 0), 90)
    whiteboard(k, a, 4.2, 1.2, 1.55)
    k.box(a, "spk_l", (0.20, 0.20, 0.30), (-2.6, -0.12, 2.15), col="#18191a", rough=0.6, **k.PL)
    k.box(a, "spk_r", (0.20, 0.20, 0.30), (2.6, -0.12, 2.15), col="#18191a", rough=0.6, **k.PL)
    k.box(a, "screen_case", (3.0, 0.10, 0.10), (0, -0.16, H - 0.10), col="#f0f0ed", **k.PL)
    k.plate(a, "seams", 1, 1, 0.004, shapes=[k.R(0.012, 0.42, (-3.0 + i * 0.75, 2.45)) for i in range(9)],
            col="#cfd0cc", **k.PL)
    k.tx(k.box(a, "cab", (5.6, 0.40, 0.80), (0, -0.20, 0), col="#f3f3f0", rough=0.4, **k.PL), "plastic")
    k.plate(a, "cab_gaps", 1, 1, 0.003, y=-0.40, shapes=[k.R(0.01, 0.72, (-2.8 + i * 0.56, 0.42)) for i in range(1, 10)],
            col="#b9bbb8", **k.PL)
    k.plate(a, "blue", 1.5, 0.14, 0.004, x=0.9, z=0.70, y=-0.40, col="#6fb3e6", rough=0.5, **k.PL)

    # ---- 뒷벽(x=L): 민트 벽의 큰 화이트보드
    a = k.place(k.asm("BackBoard", s), (L, 4.3, 0), -90)
    whiteboard(k, a, 4.8, 1.3, 1.55)

    # ---- 복도 쪽 벽(y=W): 문 2, 블라인드 내린 나무틀 창 3, 실험대(검은 상판)+개수대 4, 분전함
    for i, x in enumerate((0.85, L - 0.80)):
        a = k.place(k.asm("Door%d" % i, s), (x, W, 0)); door(k, a)
    for i, x in enumerate((3.2, 5.5, 7.8)):
        a = k.place(k.asm("CorrWin%d" % i, s), (x, W, 0))
        grid_window(k, a, 1.7, 1.35, 1.75, 2, 2, WOOD_D, "#2b3835", bar=0.07)
        k.tx(k.plate(a, "blind", 1.76, 1.45, 0.008, z=1.78, y=-0.055, col="#dde6e8", rough=0.8, fin="FABRIC"),
             "fabric")
    a = k.place(k.asm("Bench", s), (5.5, W, 0))
    k.tx(k.box(a, "cab", (6.6, 0.56, 0.80), (0, -0.28, 0), col="#f3f3f0", rough=0.4, **k.PL), "plastic")
    k.tx(k.box(a, "top", (6.66, 0.62, 0.04), (0, -0.31, 0.80), col="#1b1c1d", rough=0.3, **k.PL), "granite_black")
    k.box(a, "splash", (6.66, 0.02, 0.10), (0, -0.01, 0.84), col="#1b1c1d", rough=0.3, **k.PL)
    sx = (-2.3, -0.9, 0.9, 2.3)
    k.part(a, "basins", [k.R(0.50, 0.38, (x, -0.33)) for x in sx], 0.004, loc=(0, 0, 0.84), col=k.STEEL, **k.METAL)
    k.part(a, "bowls", [k.R(0.42, 0.30, (x, -0.33)) for x in sx], 0.002, loc=(0, 0, 0.844), col="#5f6365",
           rough=0.3, **k.METAL)
    k.part(a, "faucets", [k.C(0.014, (x, -0.10)) for x in sx], 0.28, loc=(0, 0, 0.84), col=k.CHROME, **k.METAL)
    k.part(a, "spouts", [k.R(0.025, 0.16, (x, -0.17)) for x in sx], 0.022, loc=(0, 0, 1.10), col=k.CHROME, **k.METAL)
    k.plate(a, "gaps", 1, 1, 0.003, y=-0.56, shapes=[k.R(0.01, 0.72, (-3.3 + i * 0.55, 0.42)) for i in range(1, 12)],
            col="#b9bbb8", **k.PL)
    a = k.place(k.asm("PanelBox", s), (1.75, W, 0))
    k.box(a, "box", (0.45, 0.12, 0.55), (0, -0.06, 1.35), col="#a9ab9f", rough=0.5, **k.PL)

    # ---- 바깥 창(y=0): 알루미늄 창 3조(밤 유리) + 회색 커튼 4폭
    for i, x in enumerate((2.6, 5.4, 8.2)):
        a = k.place(k.asm("OutWin%d" % i, s), (x, 0, 0), 180)
        grid_window(k, a, 1.9, 1.45, 1.65, 2, 1, "#d9dcdc", "#1c2733", bar=0.05, fin="BRUSHED_METAL")
    for i, x in enumerate((1.2, 4.0, 6.8, 9.5)):
        a = k.place(k.asm("Curtain%d" % i, s), (x, 0, 0))
        k.tx(k.box(a, "cloth", (1.25, 0.04, 2.40), (0, 0.06, 0.22), col="#8d8480", rough=0.9, fin="FABRIC"), "fabric")
        k.tx(k.part(a, "pleats", [k.R(0.06, 0.05, (-0.585 + j * 0.09, 0.105)) for j in range(14)], 2.40,
                    loc=(0, 0, 0.22), col="#9a918c", rough=0.9, fin="FABRIC"), "fabric")
    k.box(s, "curtain_rail", (L - 0.4, 0.04, 0.03), (L / 2, 0.08, 2.62), col="#e6e6e3", **k.PL)

    # ---- 교탁(전자 교탁), 앞쪽 창가
    a = k.place(k.asm("Lectern", s), (1.4, 1.7, 0), 90)
    k.box(a, "body", (0.75, 0.60, 0.98), (0, 0, 0), col="#e9e6da", rough=0.4, **k.PL)
    k.box(a, "top", (0.82, 0.66, 0.03), (0, 0, 0.98), col="#3a3d40", rough=0.4, **k.PL)

    # ---- 곡선형 책상 16개 (4줄 x 4열) + 의자 32
    f = k.asm("Desks", s)
    i = 0
    for x in (3.0, 4.6, 6.2, 7.8):
        for y in (1.35, 3.25, 5.15, 7.05):
            i += 1
            curved_desk(k, f, x, y, i)

    # ---- 카메라
    k.camera("Cam_Overview", (-4.0, -7.5, 13.0), (L / 2, W / 2, 0.5), 28)
    k.camera("Cam_t0630", (1.2, 7.7, 1.55), (9.5, 3.5, 1.1), 15)
    k.camera("Cam_t0636", (3.8, 4.2, 1.55), (10.5, 6.5, 1.2), 14)
    k.camera("Cam_t0642", (5.4, 4.2, 1.55), (10.5, 2.0, 1.2), 14)
