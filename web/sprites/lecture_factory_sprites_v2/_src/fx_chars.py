# -*- coding: utf-8 -*-
"""직원 16×24 캐릭터. 방향 4개(↗↘↙↖) × 걷기 4 + 서 있기 1 + 일하기 2 프레임.
↘(앞모습)과 ↗(뒷모습)을 그리고 ↙·↖ 는 좌우 반전으로 만든다."""
from PIL import Image, ImageOps

from fx_core import C, shade, outline_layer

HATS = {
    "주황": ("본공장_주황", "본공장_주황_어둠", "본공장_주황_밝음"),
    "파랑": ("공용_파랑", "공용_파랑_어둠", "공용_파랑_밝음"),
    "청록": ("연구소_청록", "연구소_청록_어둠", "연구소_청록_밝음"),
    "흰색": ("#F2F3F5", "#C4CAD3", "#FFFFFF"),
}
SKINS = {1: ("피부1", "피부1_그늘"), 2: ("피부2", "피부2_그늘"), 3: ("피부3", "피부3_그늘")}

# 이름, 소속, 모자, 피부, 머리색, 머리모양, 윗옷, 바지, 소품
STAFF = [
    ("공장장", "공용", "흰색", 1, "회색", "짧은", "#2E3A5C", "#3B4458", ["넥타이", "클립보드", "안전모"]),
    ("접수", "본공장", "주황", 1, "검정", "긴", "#9A8CE0", "#3B4458", []),
    ("기획", "본공장", "주황", 2, "갈색", "짧은", "#7FB7E6", "#3B4458", []),
    ("녹화", "본공장", "주황", 3, "검정", "짧은", "#4B5263", "#2A2F3C", []),
    ("집필", "본공장", "주황", 1, "진갈색", "단발", "#F0E2B6", "#5A4A3A", ["안경"]),
    ("요약", "본공장", "주황", 2, "적갈색", "긴", "#E89AB5", "#3B4458", []),
    ("편집", "본공장", "주황", 1, "모래색", "짧은", "#6E58B8", "#2A2F3C", []),
    ("책방", "본공장", "주황", 3, "갈색", "단발", "#8A9A4B", "#5A4A3A", []),
    ("QA", "본공장", "주황", 2, "남흑색", "짧은", "#DADFE7", "#3B4458", ["안경"]),
    ("출고", "본공장", "주황", 2, "검정", "짧은", "#9C6B43", "#2E3A5C", []),
    ("아나운서", "공용", "파랑", 1, "진갈색", "긴", "#E07A5F", "#3B4458", ["헤드셋"]),
    ("발음 담당", "공용", "파랑", 3, "검정", "단발", "#B89AD9", "#3B4458", []),
    ("창고지기", "공용", "파랑", 2, "회색", "짧은", "#A89060", "#2E3A5C", []),
    ("안내", "공용", "파랑", 1, "갈색", "긴", "#34508C", "#3B4458", []),
    ("쇼츠기획", "연구소", "청록", 2, "적갈색", "짧은", "#C04F8F", "#2A2F3C", []),
    ("게임기획", "연구소", "청록", 1, "남흑색", "단발", "#9BC45A", "#3B4458", []),
]
DIRS = ["↗", "↘", "↙", "↖"]
FRAMES = ["서기", "걷기1", "걷기2", "걷기3", "걷기4", "일하기1", "일하기2"]
EYE = "#1B1F2E"
SHOE = "#2A2A33"


def _canvas():
    return Image.new("RGBA", (16, 24), (0, 0, 0, 0))


def draw_base(st, view, pose, f):
    """view: 'F'(↘ 앞) 또는 'B'(↗ 뒤). pose: 서기/걷기/일하기. f: 프레임 번호(0부터)."""
    name, team, hat, skin, hair, style, shirt, pants, props = st
    img = _canvas()
    p = img.load()
    hm, hd, hl = (C(c) for c in HATS[hat])
    sk, skd = C(SKINS[skin][0]), C(SKINS[skin][1])
    hr = C(hair)
    sh, shd = C(shirt), shade(C(shirt), 0.75)
    pa, pad = C(pants), shade(C(pants), 0.7)
    shoe = C(SHOE)

    def put(x, y, c):
        if 0 <= x < 16 and 0 <= y < 24:
            p[x, y] = c

    bob = 0
    if pose == "걷기" and f in (1, 3):
        bob = -1
    U = lambda y: y + bob      # 윗몸(머리·몸통·팔)은 출렁임 적용

    # ---------------- 다리·신발
    lA = rA = 0            # +1 = 앞으로(한 칸 아래), -1 = 들림
    lx = rx = 0
    if pose == "걷기":
        if f == 0:
            lA, rA, lx, rx = 1, -1, -1, 0
        elif f == 2:
            lA, rA, lx, rx = -1, 1, 0, 1
    for y in range(18, 22):
        if not (lA < 0 and y == 21):
            for x in (5, 6):
                put(x + (lx if y >= 20 else 0), y, pa)
        if not (rA < 0 and y == 21):
            for x in (9, 10):
                put(x + (rx if y >= 20 else 0), y, pa)
    for x in (7, 8):
        put(x, 18, pa)
    put(6, 19, pad); put(9, 19, pad)
    ly = 22 if lA >= 0 else 21
    ry = 22 if rA >= 0 else 21
    if view == "F":
        for x in (5, 6, 7):
            put(x + lx, ly, shoe)
        for x in (9, 10, 11):
            put(x + rx, ry, shoe)
    else:
        for x in (4, 5, 6):
            put(x + lx, ly, shoe)
        for x in (8, 9, 10):
            put(x + rx, ry, shoe)
    # 벨트
    for x in range(5, 11):
        put(x, U(17), pad)

    # ---------------- 몸통
    for y in range(12, 17):
        for x in range(5, 11):
            put(x, U(y), sh)
        put(10, U(y), shd)
    for x in range(5, 11):
        put(x, U(16), shd if x in (5, 10) else sh)
    if view == "F":
        put(7, U(12), shade(sh, 1.25)); put(8, U(12), shade(sh, 1.25))     # 깃
        if "넥타이" in props:
            for y in range(12, 17):
                put(7, U(y), C("#F4F5F7")); put(8, U(y), C("#F4F5F7"))
            for y in (13, 14, 15):
                put(7, U(y), C("#9B2D3E"))
            put(8, U(13), C("#9B2D3E"))

    # ---------------- 팔
    if pose == "일하기":
        if view == "F":
            for y in (12, 13):
                put(4, U(y), shd); put(11, U(y), shd)
            put(5, U(14), shd); put(10, U(14), shd)
            hy1, hy2 = (15, 15) if f == 0 else (14, 15)
            put(6, U(hy1), sk); put(9, U(hy2), sk)
            put(5, U(hy1), shd if hy1 == 15 else sh)
        else:
            e1, e2 = (0, 0) if f == 0 else (-1, 0)
            for y in (12, 13, 14):
                put(4, U(y + e1), shd); put(11, U(y + e2), shd)
            put(3, U(13 + e1), shd); put(12, U(13 + e2), shd)
    else:
        sw = 0
        if pose == "걷기" and f in (0, 2):
            sw = 1 if f == 0 else -1
        lh = 16 - (1 if sw == 1 else 0)
        rh = 16 - (1 if sw == -1 else 0)
        for y in range(12, lh):
            put(4, U(y), shd)
        put(4, U(lh), sk)
        for y in range(12, rh):
            put(11, U(y), shd)
        put(11, U(rh), sk)

    # ---------------- 목·머리
    put(7, U(11), skd); put(8, U(11), skd)
    if view == "F":
        for y in range(7, 11):
            for x in range(5, 11):
                put(x, U(y), sk)
        for y in (8, 9):
            put(11, U(y), sk)
        put(5, U(10), skd)
        # 머리카락(뒤통수 쪽 = 왼쪽)
        for x in (5, 6, 7):
            put(x, U(6), hr)
        put(4, U(7), hr); put(5, U(7), hr); put(11, U(7), hr)
        put(4, U(8), hr); put(4, U(9), hr)
        if style == "긴":
            for y in (10, 11, 12):
                put(4, U(y), hr)
            put(5, U(11), hr)
        elif style == "단발":
            put(4, U(10), hr); put(11, U(10), hr)
        # 눈(각 1×2)
        e = C(EYE)
        put(8, U(8), e); put(8, U(9), e); put(10, U(8), e); put(10, U(9), e)
        if "안경" in props:
            g = C("#5E6878")
            for x in (7, 9, 11):
                put(x, U(8), g)
            for x in (7, 11):
                put(x, U(9), g)
        put(9, U(10), skd)
    else:
        for y in range(6, 11):
            for x in range(4, 12):
                put(x, U(y), hr)
        for x in (4, 11):
            put(x, U(10), (0, 0, 0, 0))
        put(4, U(8), skd); put(11, U(8), skd)          # 귀
        if style == "긴":
            for y in (11, 12, 13):
                for x in range(5, 11):
                    put(x, U(y), hr)
        elif style == "단발":
            for x in range(5, 11):
                put(x, U(11), hr)

    # ---------------- 모자
    if "안전모" in props:
        for x in range(6, 10):
            put(x, U(3), hm)
        for x in range(5, 11):
            put(x, U(4), hm)
        for x in range(4, 12):
            put(x, U(5), hm)
        for x in range(3, 13):
            put(x, U(6), hd)
        put(7, U(3), hl); put(6, U(4), hl)
    else:
        for x in range(6, 10):
            put(x, U(3), hm)
        for x in range(5, 11):
            put(x, U(4), hm)
        for x in range(5, 11):
            put(x, U(5), hd)
        put(7, U(3), hl); put(6, U(4), hl)
        if view == "F":
            for x in range(8, 13):
                put(x, U(6), hm)
            put(12, U(6), hd)
        else:
            for x in range(5, 11):
                put(x, U(6), hd)
            put(7, U(6), hm); put(8, U(6), hm)

    # ---------------- 소품
    if "헤드셋" in props:
        d = C("#3A3F4B")
        put(4, U(7), d); put(4, U(8), d); put(11, U(7), d); put(11, U(8), d)
        if view == "F":
            put(11, U(9), d); put(10, U(10), d); put(9, U(10), C("#B9C1CD"))
        put(4, U(5), d) if view == "B" else None
    if "클립보드" in props:
        bd, pp = C("#9C6634"), C("#F7F7F2")
        if view == "F" and pose != "일하기":
            for y in range(13, 18):
                for x in (12, 13):
                    put(x, U(y), bd)
            put(12, U(14), pp); put(12, U(15), pp); put(12, U(16), pp)
            put(13, U(14), pp); put(13, U(15), pp)
        elif view == "B" and pose != "일하기":
            for y in range(13, 18):
                put(12, U(y), bd)

    return outline_layer(img, C("외곽선"))


def char_frame(st, d, frame):
    pose = "서기" if frame == "서기" else ("걷기" if frame.startswith("걷기") else "일하기")
    f = 0 if frame == "서기" else int(frame[-1]) - 1
    view = "F" if d in ("↘", "↙") else "B"
    img = draw_base(st, view, pose, f)
    if d in ("↙", "↖"):
        img = ImageOps.mirror(img)
    return img


def build_chars(add):
    for st in STAFF:
        name = st[0]
        for d in DIRS:
            for fr in FRAMES:
                add(f"직원/{name}/{d}/{fr}", char_frame(st, d, fr), (8, 22),
                    staff=name, team=st[1], hat=st[2], direction=d, frame=fr)
