# 신관 3층 세미나실(큰 화이트보드가 있는 길쭉한 작은 방). 원점 = 복도 쪽 벽·개수대 벽 모서리.
# X = 복도 쪽 벽(0, 출입문) -> 안쪽 벽(L, 블라인드 창·교탁), Y = 개수대·실험대 벽(0) -> 화이트보드 벽(W).
L, W = 8.0, 4.6
MINT = "#c9efe2"
WOOD, WOOD_D = "#c79a5b", "#a97d44"
GRAY = "#9a9da0"
DESK_W = "#f1f1ee"
START = (1.2, 3.4, -100)
WORLD = 0.3


def curved_desk(k, parent, x, y, i, rz=180):
    """부채꼴 흰 책상 + 연두 의자 2개(부품 10개). 로컬: 의자는 +Y."""
    a = k.place(k.asm("Desk%02d" % i, parent), (x, y, 0), rz)
    for nm, cx, cy, r in (("c", 0, 0, 0), ("r", 0.555, 0.058, 12), ("l", -0.555, 0.058, -12)):
        k.tx(k.box(a, "top_" + nm, (0.60, 0.50, 0.03), (cx, cy, 0.71), rot=(0, 0, r), col=DESK_W, rough=0.35,
                   **k.PL), "plastic")
        k.box(a, "apron_" + nm, (0.58, 0.02, 0.46), (cx, cy - 0.20, 0.24), rot=(0, 0, r), col="#e9e9e5",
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


def chair(k, parent, nm, x, y, rz):
    """낱개 연두 의자(등받이 로컬 +Y)."""
    a = k.place(k.asm(nm, parent), (x, y, 0), rz)
    k.box(a, "seat", (0.42, 0.40, 0.035), (0, 0, 0.42), col=k.GREEN_CHAIR, rough=0.45, **k.PL)
    k.box(a, "back", (0.40, 0.03, 0.36), (0, 0.21, 0.46), col=k.GREEN_CHAIR, rough=0.45, **k.PL)
    k.part(a, "legs", [k.R(0.022, 0.022, (sx * 0.18, sy * 0.17)) for sx in (-1, 1) for sy in (-1, 1)], 0.42,
           loc=(0, 0, 0), col=GRAY, **k.METAL)


def blind_window(k, a, w, h, zc):
    """나무틀 창 + 내린 롤 블라인드(부품 3개). 원점 = 벽면 바닥 중심, 앞 -Y."""
    k.plate(a, "glass", w - 0.02, h - 0.02, 0.012, z=zc, col="#2b3835", rough=0.08, **k.PL)
    k.plate(a, "frame", w, h, 0.05, z=zc, shapes=[k.R(w, h), k.R(w - 0.14, h - 0.14)], col=WOOD_D, rough=0.5,
            fin="WOOD")
    k.tx(k.plate(a, "blind", w + 0.06, h + 0.10, 0.008, z=zc + 0.03, y=-0.055, col="#dde6e8", rough=0.8,
                 fin="FABRIC"), "fabric")


def door(k, a):
    """닫힌 나무 외여닫이문 + 위 채광창(부품 5개). 원점 = 벽면 바닥 중심, 앞 -Y."""
    k.plate(a, "frame", 1.08, 2.62, 0.06, z=1.31,
            shapes=[k.R(1.08, 2.62), k.R(0.92, 2.06, (0, -1.31 + 1.05)), k.R(0.92, 0.40, (0, -1.31 + 2.36))],
            col=WOOD_D, rough=0.5, fin="WOOD")
    k.tx(k.plate(a, "leaf", 0.93, 2.07, 0.04, z=1.05, col=WOOD, rough=0.45, fin="WOOD"), "wood")
    k.plate(a, "transom", 0.93, 0.41, 0.015, z=2.36, col="#27312f", rough=0.1, **k.PL)
    k.plate(a, "slot", 0.34, 0.09, 0.004, x=0.0, z=1.45, y=-0.04, col="#dfe6e4", rough=0.2, **k.PL)
    k.box(a, "handle", (0.03, 0.05, 0.16), (-0.38, -0.065, 0.95), col=k.CHROME, **k.METAL)


def wall_fan(k, a):
    """벽 선풍기(원점 = 벽면, 앞 -Y)."""
    k.box(a, "mount", (0.12, 0.06, 0.16), (0, -0.03, -0.08), col="#e8e8e5", **k.PL)
    k.cyl(a, "arm", 0.02, 0.16, (0, -0.20, 0), "Y", col="#e8e8e5", **k.PL)
    k.cyl(a, "motor", 0.07, 0.12, (0, -0.30, 0), "Y", col="#e8e8e5", **k.PL)
    k.cyl(a, "guard", 0.21, 0.06, (0, -0.37, 0), "Y", col="#d9dcdc", alpha=0.45, **k.METAL)


def build(k):
    H = k.H
    s = k.asm("Room")
    k.tx(k.box(s, "floor", (L + 0.3, W + 0.3, 0.05), (L / 2, W / 2, -0.05), col="#e3e2da", rough=0.25, **k.PL),
         "terrazzo")
    t = 0.075
    k.wall(s, "W_corr", (-t, W + 0.15), (-t, -0.15), col=MINT)
    k.wall(s, "W_sink", (-0.15, -t), (L + 0.15, -t), col=MINT)
    k.wall(s, "W_far", (L + t, -0.15), (L + t, W + 0.15), col=MINT)
    k.wall(s, "W_board", (L + 0.15, W + t), (-0.15, W + t), col=MINT)

    # ---- 천장: 텍스, LED 6, 천장형 에어컨 1
    c = k.asm("Ceiling")
    k.tx(k.box(c, "slab", (L + 0.3, W + 0.3, 0.04), (L / 2, W / 2, H), col="#f1f0ec", rough=0.9, **k.PL),
         "ceiling_tile")
    n = 0
    for x in (1.4, 4.0, 6.6):
        for y in (1.25, 3.35):
            n += 1
            a = k.place(k.asm("LED%d" % n, c), (x, y, H))
            k.box(a, "body", (1.24, 0.34, 0.02), (0, 0, -0.02), col="#e4e5e3", **k.PL)
            k.box(a, "lens", (1.18, 0.28, 0.003), (0, 0, -0.023), col="#ffffff", emit=3.0, **k.PL)
            k.area("L%d" % n, (x, y, H - 0.1), 50, 1.0)
    a = k.place(k.asm("AC", c), (5.3, 2.3, H)); k.ac_cassette(a)

    # ---- 화이트보드 벽(y=W): 벽을 거의 채우는 큰 화이트보드, 스피커 2, 단초점 프로젝터
    a = k.place(k.asm("Board", s), (3.75, W, 0))
    bw, bh, bz = 5.6, 1.45, 1.55
    k.plate(a, "frame", bw + 0.10, bh + 0.10, 0.03, z=bz, col=k.ALU, **k.METAL)
    k.tx(k.plate(a, "board", bw, bh, 0.036, z=bz, col="#f4f5f3", rough=0.15, **k.PL), "plastic")
    k.box(a, "tray", (bw, 0.08, 0.02), (0, -0.07, bz - bh / 2 - 0.07), col=k.ALU, **k.METAL)
    k.box(a, "spk_l", (0.20, 0.20, 0.30), (-3.15, -0.12, 2.20), col="#18191a", rough=0.6, **k.PL)
    k.box(a, "spk_r", (0.20, 0.20, 0.30), (3.15, -0.12, 2.20), col="#18191a", rough=0.6, **k.PL)
    k.box(a, "proj_arm", (0.10, 0.50, 0.05), (1.6, -0.25, 2.46), col="#e6e6e3", **k.PL)
    k.box(a, "proj", (0.36, 0.30, 0.12), (1.6, -0.62, 2.40), col="#f2f2ef", rough=0.4, **k.PL)

    # ---- 복도 쪽 벽(x=0): 닫힌 나무 문(위 채광창), 스위치, 안내판(글씨 없음)
    a = k.place(k.asm("Door", s), (0, 3.75, 0), 90); door(k, a)
    a = k.place(k.asm("Switches", s), (0, 2.6, 0), 90)
    k.plate(a, "sw", 0.24, 0.12, 0.012, z=1.25, col="#f2f2ef", **k.PL)
    k.plate(a, "ctl", 0.12, 0.12, 0.015, x=0.30, z=1.25, col="#f2f2ef", **k.PL)
    k.plate(a, "notice", 0.30, 0.42, 0.006, x=-0.05, z=1.62, col="#eef2ea", rough=0.5, **k.PL)
    k.box(a, "panel", (0.30, 0.04, 0.34), (0.75, -0.02, 0.45), col="#b3b0a2", **k.METAL)

    # ---- 개수대 벽(y=0): 검은 상판 실험대 + 개수대, 위에 블라인드 내린 나무틀 창, 벽 선풍기
    a = k.place(k.asm("Bench", s), (1.5, 0, 0), 180)
    bl = 2.4
    k.tx(k.box(a, "cab", (bl, 0.56, 0.80), (0, -0.28, 0), col="#f3f3f0", rough=0.4, **k.PL), "plastic")
    k.tx(k.box(a, "top", (bl + 0.06, 0.62, 0.04), (0, -0.31, 0.80), col="#1b1c1d", rough=0.3, **k.PL),
         "granite_black")
    k.box(a, "splash", (bl + 0.06, 0.02, 0.10), (0, -0.01, 0.84), col="#1b1c1d", rough=0.3, **k.PL)
    k.box(a, "basin", (0.50, 0.38, 0.004), (0.55, -0.33, 0.84), col=k.STEEL, **k.METAL)
    k.box(a, "bowl", (0.42, 0.30, 0.002), (0.55, -0.33, 0.844), col="#5f6365", rough=0.3, **k.METAL)
    k.cyl(a, "faucet", 0.014, 0.28, (0.55, -0.10, 0.84), "Z", col=k.CHROME, **k.METAL)
    k.box(a, "spout", (0.025, 0.16, 0.022), (0.55, -0.17, 1.10), col=k.CHROME, **k.METAL)
    k.plate(a, "gaps", 1, 1, 0.003, y=-0.56, shapes=[k.R(0.01, 0.72, (-bl / 2 + i * 0.6, 0.42)) for i in range(1, 4)],
            col="#b9bbb8", **k.PL)
    a = k.place(k.asm("SinkWin", s), (1.6, 0, 0), 180); blind_window(k, a, 1.7, 1.35, 1.75)
    for i, x in enumerate((3.6, 6.4)):
        a = k.place(k.asm("Fan%d" % i, s), (x, 0, 2.25), 180); wall_fan(k, a)
    chair(k, s, "SpareChair1", 3.3, 0.40, 180)
    chair(k, s, "SpareChair2", 3.85, 0.40, 180)

    # ---- 안쪽 벽(x=L): 블라인드 내린 나무틀 창 2, 교탁, 낮은 나무 수납장
    for i, y in enumerate((2.45, 3.65)):
        a = k.place(k.asm("FarWin%d" % i, s), (L, y, 0), -90); blind_window(k, a, 1.1, 1.35, 1.75)
    a = k.place(k.asm("Lectern", s), (7.15, 3.95, 0), -90)
    k.box(a, "body", (0.70, 0.55, 0.98), (0, 0, 0), col="#e9e6da", rough=0.4, **k.PL)
    k.box(a, "top", (0.76, 0.60, 0.03), (0, 0, 0.98), col="#3a3d40", rough=0.4, **k.PL)
    a = k.place(k.asm("Cabinet", s), (L, 3.0, 0), -90)
    k.tx(k.box(a, "body", (0.80, 0.36, 0.75), (0, -0.18, 0), col=WOOD, rough=0.5, fin="WOOD"), "wood")
    k.plate(a, "gap", 0.01, 0.68, 0.003, z=0.38, y=-0.36, col="#7a5a30", **k.PL)

    # ---- 흰 곡선 책상 4 + 연두 의자 (화이트보드를 본다)
    f = k.asm("Desks", s)
    for i, (x, y) in enumerate(((2.6, 2.35), (4.5, 2.35), (6.4, 2.35), (5.5, 0.95))):
        curved_desk(k, f, x, y + (0.25 if i == 3 else 0), i + 1)

    # ---- 카메라
    k.camera("Cam_Overview", (-3.5, -5.5, 10.0), (L / 2, W / 2, 0.5), 28)
    k.camera("Cam_t0768", (0.9, 3.0, 1.55), (8.0, 2.6, 1.1), 15)
    k.camera("Cam_t0792", (3.2, 3.4, 1.55), (8.0, 0.5, 1.1), 14)
    k.camera("Cam_t0798", (6.6, 1.2, 1.55), (1.5, 4.6, 1.3), 15)
