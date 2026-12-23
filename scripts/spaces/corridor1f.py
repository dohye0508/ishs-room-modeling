# 신관 1층 복도(하늘색 허리띠): 엘리베이터 앞 홀(서) -> 작은 세로 창이 늘어선 복도 -> 건물 끝 흰 쌍여닫이 철문(동)
# X = 길이 방향. 홀 x 0..HX (y HS..HN), 복도 x HX..L (y 0..W)
START = (4.0, 1.2, -90)
WORLD = 0.25

HX, L, W = 6.0, 22.0, 2.4
HS, HN = -1.5, 4.5
SKY = "#8fd0ea"
ALU = "#b9bec4"
GLASS_N = "#1a222c"
STEEL = "#c4c7ca"
DOOR_W = "#e3e4df"
FLOOR = "#dedcd3"


def window(k, a):
    """작은 세로 창 0.62 x 1.3: 알루미늄 틀, 위 고정창 + 아래 여닫이창, 밤 유리."""
    k.plate(a, "frame", 0, 0, 0.05, col=ALU, rough=0.35, **k.METAL,
            shapes=[k.R(0.62, 1.30, (0, 1.50)), k.R(0.50, 0.70, (0, 1.74)), k.R(0.50, 0.42, (0, 1.12))])
    k.plate(a, "glass", 0.54, 1.22, 0.012, z=1.50, col=GLASS_N, rough=0.06, **k.PL)
    k.box(a, "latch", (0.10, 0.03, 0.03), (0, -0.065, 0.93), col="#eeeeea", **k.PL)


def led(k, c, name, x, y, power, along_x=True):
    sx, sy = (1.2, 0.3) if along_x else (0.3, 1.2)
    k.box(c, "led_rim", (sx + 0.06, sy + 0.06, 0.012), (x, y, k.H - 0.012), col="#e6e7e4", **k.PL)
    k.box(c, "led", (sx, sy, 0.004), (x, y, k.H - 0.016), col="#ffffff", emit=3.0, **k.PL)
    k.area(name, (x, y, k.H - 0.1), power, 1.0)


def room_door(k, a, col, wood=False):
    """실 출입문(닫힘). 벽면 부착, 원점 = 바닥 중심."""
    k.plate(a, "frame", 0, 0, 0.05, col="#9a9c9a" if not wood else "#a9783c", rough=0.4, **k.PL,
            shapes=[k.R(1.06, 2.16, (0, 1.06)), k.R(0.94, 2.08, (0, 1.04))])
    leaf = k.plate(a, "leaf", 0.94, 2.08, 0.03, z=1.04, col=col, rough=0.45, fin="WOOD" if wood else "PLASTIC")
    k.tx(leaf, "wood" if wood else "paint")
    k.box(a, "handle", (0.13, 0.05, 0.03), (0.36, -0.055, 1.0), col=STEEL, rough=0.2, **k.METAL)


def sticker(k, a, x, z, y=-0.046):
    """노랑검정 경고 스티커."""
    k.plate(a, "warn", 0.26, 0.26, 0.002, x=x, z=z, y=y, col="#f2d21a", rough=0.5, **k.PL)
    k.plate(a, "warn_bk", 0, 0, 0.002, x=x, z=z, y=y - 0.002, col="#111111", rough=0.5, **k.PL,
            shapes=[k.R(0.26, 0.035, (0, dz)) for dz in (-0.09, -0.03, 0.03, 0.09)])


def hydrant(k, a):
    k.box(a, "box", (0.62, 0.05, 1.2), (0, -0.025, 0.25), col="#d9dad6", rough=0.4, **k.PL)
    k.plate(a, "door", 0.5, 0.75, 0.004, y=-0.05, z=0.68, col="#c9cbc7", rough=0.35, **k.PL)
    k.cyl(a, "lamp", 0.035, 0.03, (0, -0.08, 1.30), "Y", col="#d21f1f", emit=1.5, **k.PL)
    k.plate(a, "bell", 0.3, 0.14, 0.004, y=-0.05, z=1.30, col="#b81d1d", **k.PL)


def build(k):
    s = k.asm("Corridor1F")
    at = lambda name, x, y, rz: k.place(k.asm(name, s), (x, y, 0), rz)
    N = lambda name, x, y=W: at(name, x, y, 0)       # 북쪽 벽 부착(앞 = -Y)
    S = lambda name, x, y=0.0: at(name, x, y, 180)   # 남쪽 벽 부착(앞 = +Y)

    # 바닥
    k.tx(k.box(s, "floor_hall", (HX + 0.3, HN - HS + 0.3, 0.05), (HX / 2 - 0.15, (HS + HN) / 2, -0.05), col=FLOOR,
               rough=0.25, **k.PL), "terrazzo")
    k.tx(k.box(s, "floor", (L - HX + 0.15, W + 0.3, 0.05), ((HX + L) / 2 + 0.075, W / 2, -0.05), col=FLOOR,
               rough=0.25, **k.PL), "terrazzo")
    k.tx(k.box(s, "floor_strip", (0.3, HN - HS, 0.004), (1.6, (HS + HN) / 2, 0), col="#6f716c", rough=0.3, **k.PL),
         "terrazzo_dark")
    k.tx(k.box(s, "mat", (4.2, 1.15, 0.008), (L - 2.3, W / 2, 0), col="#55575a", rough=0.9, fin="FABRIC"), "fabric")
    k.box(s, "tactile", (0.9, 0.3, 0.005), (3.6, HS + 0.45, 0), col="#e6b422", rough=0.6, **k.PL)

    # 천장
    c = k.asm("Ceiling")
    k.tx(k.box(c, "slab_hall", (HX + 0.3, HN - HS + 0.3, 0.04), (HX / 2 - 0.15, (HS + HN) / 2, k.H), col="#f0efea",
               rough=0.9, **k.PL), "ceiling_tile")
    k.tx(k.box(c, "slab", (L - HX + 0.15, W + 0.3, 0.04), ((HX + L) / 2 + 0.075, W / 2, k.H), col="#f0efea",
               rough=0.9, **k.PL), "ceiling_tile")

    # 벽
    band = (1.0, SKY)
    k.wall(s, "W_hall_south", (-0.15, HS - 0.075), (HX + 0.15, HS - 0.075), band=band)
    k.wall(s, "W_hall_north", (-0.15, HN + 0.075), (HX + 0.15, HN + 0.075), band=band)
    k.wall(s, "W_hall_west", (-0.075, HS), (-0.075, HN), band=band, openings=[(2.7, 2.4, 0, 2.4)])
    k.wall(s, "W_hall_east", (HX + 0.075, HS), (HX + 0.075, HN), band=band, openings=[(1.5 + W / 2, 1.8, 0, 2.2)])
    k.wall(s, "W_south", (HX + 0.15, -0.075), (L + 0.15, -0.075), band=band)
    k.wall(s, "W_north", (HX + 0.15, W + 0.075), (L + 0.15, W + 0.075), band=band)
    k.wall(s, "W_east", (L + 0.075, 0), (L + 0.075, W), band=band)
    # 홀 서쪽(본관 쪽 긴 복도) 개구부: 밝은 판으로 막음
    k.box(s, "west_block", (0.04, 2.6, 2.5), (-0.17, 1.2, 0), col="#eceeea", emit=0.4, **k.PL)
    k.box(s, "west_band", (0.02, 2.6, 1.0), (-0.145, 1.2, 0), col="#eec9c0", emit=0.25, **k.PL)

    # 홀-복도 사이 문틀과 활짝 열린 흰 철문(벽에 붙여 젖혀 둠)
    a = at("MidFrame", HX + 0.15, W / 2, 90)
    k.plate(a, "frame", 0, 0, 0.16, y=0.155, col="#cfd1cd", rough=0.4, **k.PL,
            shapes=[k.R(1.92, 2.28, (0, 1.12)), k.R(1.80, 2.20, (0, 1.10))])
    for nm, mk, y in (("MidLeafS", S, 0.0), ("MidLeafN", N, W)):
        a = mk(nm, HX + 0.65, y)
        k.tx(k.plate(a, "leaf", 0.9, 2.16, 0.04, z=1.08, col=DOOR_W, rough=0.45, **k.PL), "paint")
    sticker(k, a, 0.0, 1.45)

    # 복도 양쪽의 작은 세로 창
    for i in range(6):
        x = 8.2 + 2.3 * i
        window(k, N("WinN_%d" % i, x))
        window(k, S("WinS_%d" % i, x))

    # 건물 끝: 흰 쌍여닫이 철문
    e = at("EndDoor", L, W / 2, -90)
    k.plate(e, "frame", 0, 0, 0.05, col="#b8bab6", rough=0.4, **k.PL,
            shapes=[k.R(1.96, 2.20, (0, 1.08)), k.R(1.84, 2.12, (0, 1.06))])
    for sx in (-1, 1):
        k.tx(k.plate(e, "leaf", 0.915, 2.12, 0.04, x=sx * 0.4625, z=1.06, col=DOOR_W, rough=0.45, **k.PL), "paint")
        k.cyl(e, "knob", 0.03, 0.06, (sx * 0.09, -0.10, 1.0), "Y", col=STEEL, rough=0.15, **k.METAL)
    k.plate(e, "seam", 0.008, 2.12, 0.002, y=-0.04, z=1.06, col="#6a6c6a", **k.PL)
    k.plate(e, "closer", 0.5, 0.07, 0.05, y=-0.04, z=2.22, col="#d6d7d3", **k.PL)
    sticker(k, e, 0.62, 1.25)
    k.plate(e, "paper", 0.5, 0.36, 0.002, x=-0.45, z=1.45, y=-0.04, col="#f7f7f4", rough=0.7, **k.PL)
    k.text(e, "미끄러짐", (-0.45, -0.044, 1.48), 0.09)
    k.text(e, "주의", (-0.45, -0.044, 1.33), 0.09)
    k.plate(e, "exit", 0.36, 0.14, 0.03, x=0.75, z=2.42, col="#1f9a55", emit=1.2, **k.PL)
    # 끝 문 옆 게시판(짙은 틀)
    b = N("BoardEnd", L - 1.0)
    k.plate(b, "rim", 0.6, 1.0, 0.02, z=1.55, col="#4a3a2c", rough=0.5, **k.PL)
    k.plate(b, "papers", 0, 0, 0.003, y=-0.02, col="#e9ecea", rough=0.7, **k.PL,
            shapes=[k.R(0.46, 0.2, (0, 1.25 + 0.3 * j)) for j in range(3)])

    # 홀 남쪽 벽: 엘리베이터, 호출 버튼, 안내판
    v = S("Elevator", 3.6, HS)
    k.plate(v, "frame", 0, 0, 0.04, col="#a9adb0", rough=0.3, **k.METAL,
            shapes=[k.R(1.30, 2.27, (0, 1.115)), k.R(1.0, 2.1, (0, 1.05))])
    for sx in (-1, 1):
        k.tx(k.plate(v, "leaf", 0.495, 2.1, 0.015, x=sx * 0.25, z=1.05, col="#b4b8bb", rough=0.3, **k.METAL),
             "brushed")
    k.plate(v, "notice", 0.22, 0.16, 0.002, y=-0.015, z=1.5, col="#f1f1ee", **k.PL)
    k.plate(v, "call", 0.12, 0.34, 0.015, x=-0.95, z=1.2, col="#b4b8bb", rough=0.3, **k.METAL)
    k.plate(v, "call_btn", 0.04, 0.04, 0.004, x=-0.95, z=1.2, y=-0.015, col="#d02a2a", emit=1.0, **k.PL)
    b = S("InfoBoard", 2.2, HS)
    k.plate(b, "rim", 0.8, 1.3, 0.02, z=1.55, col="#2a2f3a", rough=0.5, **k.PL)
    k.plate(b, "cards", 0, 0, 0.003, y=-0.02, col="#d9c9a8", rough=0.6, **k.PL,
            shapes=[k.R(0.6, 0.18, (0, 1.15 + 0.27 * j)) for j in range(4)])
    hydrant(k, S("Hydrant", 5.2, HS))

    # 홀 북쪽 벽: 회색 철문, 나무문, 포스터 / 동쪽 벽 포스터
    room_door(k, N("DoorSteel", 1.4, HN), "#c9cbc8")
    room_door(k, N("DoorWood", 4.4, HN), "#c99a5a", wood=True)
    p = N("Poster", 2.9, HN)
    k.plate(p, "sheet", 0.5, 0.7, 0.003, z=1.5, col="#2a4f9a", rough=0.6, **k.PL)
    k.plate(p, "cells", 0, 0, 0.002, y=-0.003, col="#e8ecf2", rough=0.6, **k.PL,
            shapes=[k.R(0.12, 0.12, (-0.15 + 0.15 * i, 1.3 + 0.16 * j)) for i in range(3) for j in range(3)])
    # 계단 쪽(홀 동쪽 벽 북측): 막힌 벽에 난간 손잡이만
    r = at("Rail", HX, 3.6, -90)
    k.cyl(r, "rail", 0.02, 1.4, (-0.7, -0.07, 0.9), "X", col="#8a5a34", rough=0.4, fin="WOOD")

    # 조명
    for i in range(5):
        led(k, c, "L%d" % i, 7.6 + 3.2 * i, W / 2, 55)
    led(k, c, "LH0", 3.0, 0.3, 95, False)
    led(k, c, "LH1", 3.0, 3.2, 95, False)

    # 카메라
    k.camera("Cam_Overview", (11, -14, 20), (11, 1.2, 0), 28)
    k.camera("Cam_Door", (5.2, 1.3, 1.55), (22, 1.2, 1.2), 15)       # t0492: 문틀에서 복도 안쪽
    k.camera("Cam_End", (15.5, 1.1, 1.55), (22, 1.2, 1.2), 15)       # t0498: 끝 출입문과 매트
    k.camera("Cam_Back", (17.0, 1.3, 1.55), (6, 1.2, 1.2), 15)       # t0576: 창 줄, 홀 쪽
    k.camera("Cam_Hall", (2.2, 3.4, 1.55), (4.2, -1.5, 1.2), 15)     # t0582: 엘리베이터 홀
