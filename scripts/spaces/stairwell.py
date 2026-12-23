"""신관 계단실(1층 -> 2층), 중간 참, 엘리베이터 홀.
평면: 홀 x0..5.6, y0..3 (1층 z=0, 2층 z=3.6). 계단통 x0..3.4, y3..7.6.
 1단계 계단 x1.8..3.4 (+Y 로 오름, z0->1.8), 참 y5.9..7.6 (z=1.8), 2단계 계단 x0..1.6 (-Y 로 오름, z1.8->3.6).
 엘리베이터 x3.4..5.6 의 y=3 벽."""
import math

START = (2.6, 1.2, 0)
WORLD = 0.25

N = 11                  # 한 단계의 단 수(챌판)
RISE = 1.8 / N          # 0.1636
TREAD = 0.29
RUN = TREAD * (N - 1)   # 2.9
Y0, YL, YN = 3.0, 3.0 + RUN, 7.6
FL2, TOP = 3.6, 6.4
TH = math.atan2(RISE, TREAD)
SL = RUN / math.cos(TH)
BLUE = "#8fd0ea"
WOODR = "#a5562f"
YEL = "#e0a51e"
NIGHT = "#1c2733"


def build(k):
    s = k.asm("Stairwell")
    W = 5.6

    # ---- 바닥
    k.tx(k.box(s, "floor1", (W, YN, 0.05), (W / 2, YN / 2, -0.05), col="#dcdad2", rough=0.2, **k.PL), "terrazzo")
    k.tx(k.box(s, "floor2", (W, Y0, 0.3), (W / 2, Y0 / 2, FL2 - 0.3), col="#dcdad2", rough=0.2, **k.PL), "terrazzo")
    k.tx(k.box(s, "ceil1", (W, Y0, 0.3), (W / 2, Y0 / 2, 3.0), col="#f1f0ec", rough=0.9, **k.PL), "ceiling_tile")

    # ---- 계단 (박스)
    st = k.asm("Steps", s)
    for i in range(1, N):
        k.tx(k.box(st, "a", (1.6, TREAD, i * RISE), (2.6, Y0 + (i - 0.5) * TREAD, 0), col="#bdbab2", rough=0.4,
                   **k.PL), "terrazzo_dark")
        k.tx(k.box(st, "b", (1.6, TREAD, 1.8 + i * RISE), (0.8, YL - (i - 0.5) * TREAD, 0), col="#bdbab2",
                   rough=0.4, **k.PL), "terrazzo_dark")
    k.tx(k.box(st, "landing", (3.4, YN - YL, 1.8), (1.7, (YL + YN) / 2, 0), col="#dcdad2", rough=0.2, **k.PL),
         "terrazzo")
    k.tx(k.box(st, "mid_wall", (0.2, RUN, 1.8), (1.7, Y0 + RUN / 2, 0), col=k.WHITE, rough=0.7, **k.PL), "paint")

    # ---- 벽: 홀(층별)
    for lv, z in (("1", 0.0), ("2", FL2)):
        h = 3.6 if z == 0 else TOP - FL2
        band = (1.1, BLUE)
        k.wall(s, "W_south" + lv, (0, 0), (W, 0), h=h, z=z, band=band)
        k.wall(s, "W_east" + lv, (W, 0), (W, Y0), h=h, z=z, band=band, openings=[(1.5, 2.2, 0, 2.4)])
        k.box(s, "corr_block" + lv, (0.04, 2.4, 2.5), (W + 0.1, 1.5, z), col="#c9d2d6", rough=0.6, **k.PL)
        k.wall(s, "W_west" + lv, (0, 0), (0, Y0), h=h, z=z, band=band,
               openings=[(1.5, 1.2, 1.2, 2.2)] if z == 0 else [])
        k.wall(s, "W_elev" + lv, (3.4, Y0), (W, Y0), h=h, z=z, band=band, openings=[(1.1, 1.0, 0, 2.1)])
        # 엘리베이터
        e = k.place(k.asm("Elev" + lv, s), (4.5, Y0, z))
        k.box(e, "doorL", (0.5, 0.04, 2.1), (-0.251, 0.05, 0), col=k.STEEL, rough=0.3, **k.METAL)
        k.box(e, "doorR", (0.5, 0.04, 2.1), (0.251, 0.05, 0), col=k.STEEL, rough=0.3, **k.METAL)
        k.box(e, "back", (1.1, 0.02, 2.2), (0, 0.1, 0), col="#2a2c2e", **k.PL)
        for fx in (-0.56, 0.56):
            k.box(e, "jamb", (0.12, 0.03, 2.1), (fx, -0.09, 0), col=k.CHROME, rough=0.3, **k.METAL)
        k.box(e, "head", (1.24, 0.03, 0.12), (0, -0.09, 2.1), col=k.CHROME, rough=0.3, **k.METAL)
        k.box(e, "indicator", (0.5, 0.02, 0.1), (0, -0.115, 2.2), col="#1a1a1c", **k.PL)
        k.box(e, "button", (0.1, 0.015, 0.25), (0.85, -0.09, 0.95), col=k.STEEL, rough=0.3, **k.METAL)
        k.box(e, "tactile", (0.6, 0.3, 0.005), (0, -0.5, 0), col=YEL, rough=0.6, **k.PL)
        # 조명
        for j, x in enumerate((1.5, 4.1)):
            zc = 3.0 if z == 0 else TOP
            k.box(s, "led" + lv, (0.3, 1.2, 0.02), (x, 1.5, zc - 0.02), col="#ffffff", emit=3.0, **k.PL)
            k.area(f"L{lv}{j}", (x, 1.5, zc - 0.1), 70)
    k.wall(s, "W_under", (0, Y0), (1.6, Y0), h=FL2, band=(1.1, BLUE))

    # 1층 홀 서쪽 창
    k.box(s, "win1_glass", (0.02, 1.2, 1.0), (-0.03, 1.5, 1.2), col=NIGHT, rough=0.1, **k.PL)
    wf = k.place(k.asm("Win1", s), (0.075, 1.5, 0), 90)
    k.plate(wf, "frame", 1.3, 1.1, 0.04, x=0, z=1.7, y=0,
            shapes=[k.R(1.3, 1.1), k.R(0.58, 0.55, (-0.31, 0.22)), k.R(0.58, 0.55, (0.31, 0.22)),
                    k.R(0.58, 0.33, (-0.31, -0.3)), k.R(0.58, 0.33, (0.31, -0.3))], col=k.ALU, **k.METAL)

    # 소화전함 (1층 남쪽 벽)
    f = k.place(k.asm("Hydrant", s), (4.3, 0.075, 0), 180)
    k.box(f, "box", (0.65, 0.16, 1.2), (0, -0.08, 0.3), col="#d9d6cb", rough=0.5, fillet=0.01, **k.PL)
    k.box(f, "door", (0.55, 0.01, 0.7), (0, -0.165, 0.35), col="#c9c6bb", rough=0.5, **k.PL)
    k.box(f, "red", (0.4, 0.01, 0.12), (0, -0.165, 1.3), col="#c8242a", **k.PL)
    k.cyl(f, "lamp", 0.04, 0.05, (0, -0.2, 1.62), "Y", col="#e02020", emit=1.0, **k.PL)

    # ---- 벽: 계단통 (전체 높이)
    k.wall(s, "W_stair_w", (0, Y0), (0, YN), h=TOP, base=None)
    k.wall(s, "W_stair_e", (3.4, Y0), (3.4, YN), h=TOP, base=None)
    k.wall(s, "W_stair_n", (0, YN), (3.4, YN), h=TOP, base=None, openings=[(1.7, 2.6, 3.7, 4.7)])
    k.box(s, "winN_glass", (2.7, 0.02, 1.1), (1.7, YN + 0.03, 3.65), col=NIGHT, rough=0.1, **k.PL)
    k.plate(s, "winN_frame", 2.7, 1.1, 0.05, x=1.7, z=4.2, y=YN - 0.07,
            shapes=[k.R(2.7, 1.1), k.R(0.8, 0.98, (-0.87, 0)), k.R(0.8, 0.98, (0, 0)), k.R(0.8, 0.98, (0.87, 0))],
            col=k.ALU, **k.METAL)
    # 참의 허리띠
    xe, xw, yn = 3.4 - 0.077, 0.077, YN - 0.077
    k.box(s, "band_n", (3.25, 0.004, 1.1), (1.7, yn, 1.8), col=BLUE, rough=0.7, **k.PL)
    k.box(s, "band_w", (0.004, YN - YL, 1.1), (xw, (YL + YN) / 2, 1.8), col=BLUE, rough=0.7, **k.PL)
    k.box(s, "band_e", (0.004, YN - YL, 1.1), (xe, (YL + YN) / 2, 1.8), col=BLUE, rough=0.7, **k.PL)
    k.box(s, "base_n", (3.25, 0.008, 0.1), (1.7, yn - 0.004, 1.8), col=k.BLACK, **k.PL)

    # ---- 경사 부재 (허리띠, 손잡이, 가운데 난간)
    def slope(name, x, y, z, up_plus_y):
        a = k.asm(name, s)
        a.location = (x, y, z)
        a.rotation_euler = (TH, 0, 0 if up_plus_y else math.pi)
        return a

    a = slope("Slope1", xe - 0.002, Y0, 0, True)
    k.box(a, "band", (0.006, SL, 1.4), (0, 0.62 + SL / 2, -0.3), col=BLUE, rough=0.7, **k.PL)
    k.cyl(a, "rail", 0.02, SL + 0.3, (-0.07, 0.1, 0.9), "Y", col=WOODR, rough=0.4, fin="WOOD")
    a = slope("Slope2", xw + 0.002, YL, 1.8, False)
    k.box(a, "band", (0.006, SL + 0.62, 1.4), (0, (SL + 0.62) / 2, -0.3), col=BLUE, rough=0.7, **k.PL)
    k.cyl(a, "rail", 0.02, SL + 0.3, (-0.07, 0.0, 0.9), "Y", col=WOODR, rough=0.4, fin="WOOD")
    a = slope("Guard2", 1.65, YL, 1.8, False)
    k.box(a, "panel", (0.03, SL + 0.1, 1.0), (0, (SL + 0.1) / 2, 0), col="#9aa3a8", rough=0.3, **k.METAL)
    k.cyl(a, "rail", 0.025, SL + 0.1, (0, 0, 1.02), "Y", col=k.STEEL, rough=0.3, **k.METAL)
    # 참의 수평 손잡이
    zr = 1.8 + 0.88
    k.cyl(s, "rail_e", 0.02, 1.5, (xe - 0.07, YL, zr), "Y", col=WOODR, rough=0.4, fin="WOOD")
    k.cyl(s, "rail_w", 0.02, 1.5, (xw + 0.07, YL, zr), "Y", col=WOODR, rough=0.4, fin="WOOD")
    k.cyl(s, "rail_n", 0.02, 3.1, (0.15, yn - 0.07, zr), "X", col=WOODR, rough=0.4, fin="WOOD")
    # 2층 난간(계단통 쪽)
    k.box(s, "guard_top", (1.8, 0.06, 1.1), (2.5, Y0 + 0.03, FL2), col="#9aa3a8", rough=0.3, **k.METAL)
    k.cyl(s, "guard_rail", 0.025, 1.8, (1.6, Y0 + 0.03, FL2 + 1.12), "X", col=k.STEEL, rough=0.3, **k.METAL)

    # ---- 점자블록
    for nm, x, y, z in (("t1", 2.6, 2.6, 0), ("t2", 2.6, YL + 0.45, 1.8), ("t3", 0.8, YL + 0.45, 1.8),
                        ("t4", 0.8, 2.6, FL2)):
        k.box(s, nm, (1.5, 0.3, 0.006), (x, y, z), col=YEL, rough=0.6, **k.PL)

    # ---- 천장
    c = k.asm("Ceiling")
    k.tx(k.box(c, "slab", (W + 0.2, YN + 0.2, 0.04), (W / 2, YN / 2, TOP), col="#f1f0ec", rough=0.9, **k.PL),
         "ceiling_tile")
    for j, y in enumerate((4.3, 6.6)):
        k.box(c, "led", (1.2, 0.3, 0.02), (1.7, y, TOP - 0.02), col="#ffffff", emit=3.0, **k.PL)
        k.area(f"LS{j}", (1.7, y, TOP - 0.1), 160, 1.2)
    k.area("LS_low", (2.6, 4.2, 2.9), 40, 0.6)

    # ---- 카메라
    k.camera("Cam_Overview", (-5, -7, 13), (2.6, 3.6, 2.0), 24)
    k.camera("Cam_t0144", (3.6, 0.9, 1.55), (2.4, 4.5, 1.5), 14)
    k.camera("Cam_t0156", (2.6, 3.2, 1.75), (2.0, 7.6, 3.0), 14)
    k.camera("Cam_t0168", (2.6, 6.8, 3.35), (0.8, 3.0, 4.6), 14)
    k.camera("Cam_t0468", (0.8, 1.6, FL2 + 1.55), (1.6, 7.0, 3.4), 14)
