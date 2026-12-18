# -*- coding: utf-8 -*-
"""바닥·벽·집기·문패·말풍선·아이콘 스프라이트를 1배 크기로 그린다."""
import math
from collections import OrderedDict

from PIL import Image, ImageDraw

from fx_core import (C, Iso, iso_box, iso_flat, iso_line, paint_wall, shade, outline_layer,
                     draw_text, text_w, FONT_PX, WALL_H, PART_H)

SPRITES = OrderedDict()   # 이름 → {"img", "anchor", 그 밖의 메타}
OL = C("외곽선")


def add(name, img, anchor=None, **meta):
    d = {"img": img, "anchor": anchor}
    d.update(meta)
    SPRITES[name] = d
    return d


def crop_alpha(img, anchor):
    bb = img.getbbox()
    if bb is None:
        return img, anchor
    out = img.crop(bb)
    return out, (anchor[0] - bb[0], anchor[1] - bb[1])


def make_obj(name, fw, fh, hmax, fn, **meta):
    """발자국 fw×fh 타일 집기. anchor = 발자국 원점 격자점(위 꼭짓점)의 스프라이트 안 좌표."""
    W = int((fw + fh) * 16) + 16
    H = int((fw + fh) * 8) + hmax + 16
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    iso = Iso(int(math.ceil(fh * 16)) + 8, hmax + 8)
    fn(img, iso)
    out, anc = crop_alpha(img, (iso.ox, iso.oy))
    meta.setdefault("footprint", [fw, fh])
    return add(name, out, anc, **meta)


def B(img, iso, fx, fy, fw, fh, z0, hz, base, outline=True, rim=True, top=None, right=None):
    """색 하나로 상자: 윗면 밝게, 오른쪽 면 어둡게."""
    base = C(base) if isinstance(base, str) else base
    t = top if top is not None else shade(base, 1.18)
    r = right if right is not None else shade(base, 0.78)
    iso_box(img, iso, fx, fy, fw, fh, z0, hz, t, base, r,
            outline=OL if outline else None, rim=shade(t, 1.12) if rim else None)


# ================================================================= 바닥 타일
def _rng(seed):
    s = seed * 2654435761 % (2 ** 32)
    while True:
        s = (1103515245 * s + 12345) % (2 ** 31)
        yield s


def tile_canvas():
    return Image.new("RGBA", (32, 16), (0, 0, 0, 0)), Iso(16, 0)


def tile_mask_pixels(iso):
    pix = []
    for py in range(16):
        for px in range(32):
            u, v = iso.uv(px, py)
            if 0 <= u < 1 and 0 <= v < 1:
                pix.append((px, py, u, v))
    return pix


def floor_tile(base, dots, seed, seam=None, grain=None, lines=None):
    img, iso = tile_canvas()
    iso_flat(img, iso, 0, 0, 1, 1, C(base))
    p = img.load()
    rnd = _rng(seed)
    pix = tile_mask_pixels(iso)
    for px, py, u, v in pix:
        r = next(rnd) % 100
        if dots and r < 6:
            p[px, py] = C(dots[0])
        elif dots and len(dots) > 1 and r < 9:
            p[px, py] = C(dots[1])
        if seam and (u < 0.045 or v < 0.045):
            p[px, py] = C(seam)
        if grain:
            # 나무 마루: x 방향 널(4줄), 줄 사이 결
            k = v * 4
            if abs(k - round(k)) < 0.07 and 0.02 < v < 0.98:
                p[px, py] = C(grain[0])
            elif grain and (r % 37 == 0):
                p[px, py] = C(grain[1])
            off = 0.5 if int(k) % 2 else 0.0
            if abs(((u + off) % 1.0) - 0.0) < 0.03:
                p[px, py] = C(grain[0])
        if lines and (u < 0.04 or v < 0.04):
            p[px, py] = C(lines)
    return img


def build_tiles():
    add("바닥/본공장_콘크리트_1", floor_tile("본공장_콘크리트", ["본공장_콘크리트_점", "본공장_콘크리트_밝은점"], 3,
                                       seam="본공장_줄눈"), (16, 0), footprint=[1, 1])
    add("바닥/본공장_콘크리트_2", floor_tile("본공장_콘크리트", ["본공장_콘크리트_밝은점", "본공장_콘크리트_점"], 11,
                                       seam="본공장_줄눈"), (16, 0), footprint=[1, 1])
    add("바닥/통로_콘크리트", floor_tile("통로_콘크리트", ["통로_점"], 5, seam="통로_줄눈"),
        (16, 0), footprint=[1, 1])
    add("바닥/대기마당_나무", floor_tile("대기마당_나무", None, 7, grain=["대기마당_나무_결", "대기마당_나무_밝음"]),
        (16, 0), footprint=[1, 1])
    add("바닥/연구소_청록", floor_tile("연구소_청록바닥", ["연구소_청록바닥_줄"], 9, lines="연구소_청록바닥_줄"),
        (16, 0), footprint=[1, 1])
    add("바닥/공용", floor_tile("공용_바닥", ["공용_바닥_줄"], 13, seam="공용_바닥_줄"), (16, 0), footprint=[1, 1])
    # 안전선 덮개(타일 한 변)
    for zone, col in (("본공장", "본공장_주황"), ("공용", "공용_파랑"), ("연구소", "연구소_청록")):
        for edge in ("↗", "↘", "↙", "↖"):
            img, iso = tile_canvas()
            p = img.load()
            for px, py, u, v in tile_mask_pixels(iso):
                hit = {"↗": v < 0.09, "↘": u > 0.91, "↙": v > 0.91, "↖": u < 0.09}[edge]
                if hit:
                    p[px, py] = C(col)
            add(f"바닥/안전선_{zone}_{edge}", img, (16, 0), footprint=[1, 1])
    # 줄 서는 자리
    for name, col in (("결재", "승인_노랑"), ("목소리", "공용_파랑")):
        img, iso = tile_canvas()
        p = img.load()
        for px, py, u, v in tile_mask_pixels(iso):
            ring = 0.16 <= u <= 0.84 and 0.16 <= v <= 0.84 and not (0.26 < u < 0.74 and 0.26 < v < 0.74)
            foot = (0.36 < u < 0.47 or 0.53 < u < 0.64) and 0.34 < v < 0.66
            if ring or foot:
                p[px, py] = C(col)
        add(f"바닥/줄자리_{name}", img, (16, 0), footprint=[1, 1])


# ================================================================= 벽
def build_walls():
    def back(img, iso, zone=None, window=False):
        iso_box(img, iso, -0.0, -0.3, 1, 0.3, 0, WALL_H, C("벽_윗면"), C("뒷벽"), shade(C("뒷벽"), 0.85),
                outline=OL)
        if zone:
            paint_wall(img, iso, "뒤", 0, 1, 0, 3, C(zone), pos=0)
        if window:
            paint_wall(img, iso, "뒤", 0.18, 0.82, 22, 34, C("유리_테"), pos=0)
            paint_wall(img, iso, "뒤", 0.25, 0.75, 23, 33, C("벽_창"), pos=0)
            paint_wall(img, iso, "뒤", 0.25, 0.42, 27, 33, C("벽_창_밝음"), pos=0)

    def left(img, iso, zone=None, shutter=False):
        iso_box(img, iso, -0.3, 0, 0.3, 1, 0, WALL_H, C("벽_윗면"), shade(C("왼벽"), 0.9), C("왼벽"),
                outline=OL)
        if zone:
            paint_wall(img, iso, "왼", 0, 1, 0, 3, C(zone), pos=0)
        if shutter:
            paint_wall(img, iso, "왼", 0.08, 0.92, 0, 28, C("셔터_줄"), pos=0)
            paint_wall(img, iso, "왼", 0.12, 0.88, 0, 26, C("셔터"), pos=0)
            for z in range(3, 26, 4):
                paint_wall(img, iso, "왼", 0.12, 0.88, z, z + 1, C("셔터_줄"), pos=0)
            paint_wall(img, iso, "왼", 0.04, 0.96, 0, 2, C("승인_노랑"), pos=0)

    for zone_name, col in ((None, None), ("본공장", "본공장_주황"), ("공용", "공용_파랑"), ("연구소", "연구소_청록")):
        suf = f"_{zone_name}" if zone_name else ""
        make_obj(f"벽/뒷벽_1칸{suf}", 1, 0.3, WALL_H + 4, lambda i, s, c=col: back(i, s, c), plane="y=0 선 위")
        make_obj(f"벽/왼벽_1칸{suf}", 0.3, 1, WALL_H + 4, lambda i, s, c=col: left(i, s, c), plane="x=0 선 위")
    make_obj("벽/뒷벽_창문", 1, 0.3, WALL_H + 4, lambda i, s: back(i, s, None, True), plane="y=0 선 위")
    make_obj("벽/왼벽_셔터문", 0.3, 1, WALL_H + 4, lambda i, s: left(i, s, "본공장_주황", True), plane="x=0 선 위")

    def partition(img, iso):
        # 유리 칸막이(세로 = y 방향으로 뻗음), x=0 선 위에 선다
        iso_box(img, iso, -0.06, 0, 0.12, 1, 0, 3, C("철_밝음"), C("철"), C("철_어둠"), outline=OL)
        iso_box(img, iso, -0.04, 0.02, 0.08, 0.96, 3, PART_H - 4, C("유리", 150), C("유리", 120),
                C("유리", 150), outline=None)
        iso_box(img, iso, -0.06, 0, 0.12, 1, PART_H - 1, 2, C("철_밝음"), C("유리_테"), C("철"), outline=OL)
        iso_box(img, iso, -0.06, 0.0, 0.12, 0.1, 0, PART_H + 1, C("철_밝음"), C("유리_테"), C("철"), outline=OL)
    make_obj("벽/칸막이_유리_세로", 0.12, 1, PART_H + 6, partition, plane="x=k 선 위(앵커=선 위 위쪽 끝)")


# ================================================================= 집기
def legs(img, iso, fx, fy, fw, fh, h, col="철_어둠", t=0.1):
    for (a, b) in ((fx, fy), (fx + fw - t, fy), (fx, fy + fh - t), (fx + fw - t, fy + fh - t)):
        B(img, iso, a, b, t, t, 0, h, col, rim=False)


def bench_base(img, iso, fw, fh, top="합판"):
    legs(img, iso, 0.05, 0.05, fw - 0.1, fh - 0.1, 9)
    B(img, iso, 0.12, 0.12, fw - 0.24, fh - 0.24, 3, 1, "철", rim=False)        # 아래 받침
    B(img, iso, 0, 0, fw, fh, 9, 3, top)
    return 12   # 윗면 높이


def monitor(img, iso, fx, fy, z, face="+y", w=0.55, glow=True):
    if face == "+y":
        B(img, iso, fx + w / 2 - 0.06, fy - 0.02, 0.12, 0.12, z, 3, "철_어둠", rim=False)
        iso_box(img, iso, fx, fy, w, 0.09, z + 3, 9, C("화면_검정"), C("화면_빛"), C("화면_검정"), outline=OL)
        for k, (a, b) in enumerate(((0.1, 0.7), (0.1, 0.5), (0.1, 0.8))):
            paint_wall(img, iso, "뒤", fx + w * a, fx + w * b, z + 9 - 2 * k - 2, z + 9 - 2 * k - 1,
                       C("화면_검정"), pos=fy + 0.09)
    else:  # +x 를 바라봄
        B(img, iso, fx - 0.02, fy + w / 2 - 0.06, 0.12, 0.12, z, 3, "철_어둠", rim=False)
        iso_box(img, iso, fx, fy, 0.09, w, z + 3, 9, C("화면_검정"), C("화면_검정"), C("화면_빛"), outline=OL)


def papers(img, iso, fx, fy, z, n=3, w=0.32, d=0.26, col="종이"):
    B(img, iso, fx, fy, w, d, z, n, col, rim=False)


def build_benches():
    # 기본 작업대(가로 2×1, 세로 1×2)
    make_obj("집기/작업대", 2, 1, 20, lambda i, s: bench_base(i, s, 2, 1))
    make_obj("집기/작업대_세로", 1, 2, 20, lambda i, s: bench_base(i, s, 1, 2))

    def v_접수(i, s):
        z = bench_base(i, s, 2, 1)
        papers(i, s, 0.2, 0.3, z, 2, col="상자")
        papers(i, s, 0.22, 0.32, z + 2, 2)
        papers(i, s, 0.7, 0.3, z, 4, col="종이")
        B(i, s, 1.2, 0.25, 0.55, 0.45, z, 5, "공용_파랑_밝음")      # 서류함
        papers(i, s, 1.25, 0.3, z + 5, 1)

    def v_기획(i, s):
        z = bench_base(i, s, 2, 1)
        for k, col in enumerate(("승인_노랑_밝음", "본공장_주황_밝음", "연구소_청록_밝음", "종이")):
            B(i, s, 0.2 + 0.28 * k, 0.45, 0.2, 0.2, z, 1, col, rim=False)
        monitor(i, s, 1.2, 0.2, z)

    def v_녹화(i, s):
        z = bench_base(i, s, 2, 1)
        monitor(i, s, 0.25, 0.2, z, w=0.6)
        B(i, s, 1.2, 0.35, 0.5, 0.3, z, 3, "철_어둠")              # 녹화기
        B(i, s, 1.3, 0.4, 0.12, 0.12, z + 3, 1, "본공장_주황", rim=False)

    def v_집필(i, s):
        z = bench_base(i, s, 2, 1)
        monitor(i, s, 0.7, 0.18, z, w=0.6)
        B(i, s, 0.65, 0.6, 0.6, 0.18, z, 1, "철_밝음", rim=False)   # 자판
        papers(i, s, 0.12, 0.3, z, 5)
        papers(i, s, 1.5, 0.35, z, 2)

    def v_요약(i, s):
        z = bench_base(i, s, 1, 2)
        papers(i, s, 0.3, 0.2, z, 3, w=0.3, d=0.3)
        papers(i, s, 0.3, 0.7, z, 1, w=0.35, d=0.35)
        B(i, s, 0.45, 0.85, 0.06, 0.2, z + 1, 1, "승인_노랑", rim=False)     # 형광펜
        papers(i, s, 0.3, 1.3, z, 4, w=0.3, d=0.3)

    def v_편집(i, s):
        z = bench_base(i, s, 2, 1)
        monitor(i, s, 0.25, 0.2, z, w=0.6)
        monitor(i, s, 1.05, 0.2, z, w=0.6)
        B(i, s, 0.5, 0.65, 0.9, 0.15, z, 1, "철_밝음", rim=False)

    def v_책방(i, s):
        z = bench_base(i, s, 2, 1)
        for k, col in enumerate(("공용_파랑", "본공장_주황", "연구소_청록", "실패_빨강_어둠")):
            B(i, s, 0.2, 0.3, 0.45, 0.35, z + 2 * k, 2, col, rim=False)
        B(i, s, 1.0, 0.25, 0.7, 0.5, z, 1, "종이", rim=False)        # 펼친 책
        iso_line(i, s, (1.35, 0.25), (1.35, 0.75), C("철_어둠"), z + 1)

    def v_QA(i, s):
        z = bench_base(i, s, 2, 1)
        papers(i, s, 0.3, 0.3, z, 2)
        B(i, s, 1.3, 0.3, 0.1, 0.1, z, 12, "철_어둠", rim=False)       # 돋보기 등 기둥
        B(i, s, 0.95, 0.35, 0.45, 0.3, z + 10, 3, "철_밝음")
        B(i, s, 1.02, 0.4, 0.3, 0.2, z + 9, 1, "벽_창_밝음", rim=False)
        B(i, s, 0.4, 0.65, 0.3, 0.2, z, 4, "상자")

    def v_출고(i, s):
        z = bench_base(i, s, 2, 1)
        B(i, s, 0.25, 0.25, 0.6, 0.5, z, 8, "상자")
        iso_line(i, s, (0.55, 0.25), (0.55, 0.75), C("상자_테이프"), z + 8)
        B(i, s, 1.2, 0.35, 0.3, 0.3, z, 4, "본공장_주황")              # 테이프
        B(i, s, 1.27, 0.42, 0.16, 0.16, z + 4, 0, "벨트", rim=False)

    for room, fn, fw, fh in (("접수", v_접수, 2, 1), ("기획", v_기획, 2, 1), ("녹화", v_녹화, 2, 1),
                             ("집필", v_집필, 2, 1), ("요약", v_요약, 1, 2), ("편집", v_편집, 2, 1),
                             ("책방", v_책방, 2, 1), ("QA", v_QA, 2, 1), ("출고", v_출고, 2, 1)):
        make_obj(f"집기/작업대_{room}", fw, fh, 34, fn, room=room)


def build_conveyors():
    dirs = {"↘": (1, 0), "↙": (0, 1), "↖": (-1, 0), "↗": (0, -1)}
    for name, (dx, dy) in dirs.items():
        for fr in range(2):
            def fn(i, s, dx=dx, dy=dy, fr=fr):
                iso_box(i, s, 0, 0, 1, 1, 0, 6, C("벨트"), C("철"), C("철_어둠"), outline=OL)
                z = 6
                along_x = dx != 0
                sgn = dx if along_x else dy
                for k in range(4):
                    t = ((k + fr * 0.5) / 4.0) % 1.0
                    if sgn < 0:
                        t = 1 - t
                    if along_x:
                        iso_line(i, s, (t, 0.16), (t, 0.84), C("벨트_롤러"), z)
                    else:
                        iso_line(i, s, (0.16, t), (0.84, t), C("벨트_롤러"), z)
                col = C("본공장_주황")
                if along_x:
                    iso_line(i, s, (0, 0.07), (1, 0.07), col, z)
                    iso_line(i, s, (0, 0.93), (1, 0.93), col, z)
                    a = 0.5 + 0.12 * sgn
                    iso_line(i, s, (a - 0.16 * sgn, 0.36), (a, 0.5), C("본공장_주황_밝음"), z)
                    iso_line(i, s, (a, 0.5), (a - 0.16 * sgn, 0.64), C("본공장_주황_밝음"), z)
                else:
                    iso_line(i, s, (0.07, 0), (0.07, 1), col, z)
                    iso_line(i, s, (0.93, 0), (0.93, 1), col, z)
                    a = 0.5 + 0.12 * sgn
                    iso_line(i, s, (0.36, a - 0.16 * sgn), (0.5, a), C("본공장_주황_밝음"), z)
                    iso_line(i, s, (0.5, a), (0.64, a - 0.16 * sgn), C("본공장_주황_밝음"), z)
            make_obj(f"집기/컨베이어_{name}_{fr + 1}", 1, 1, 10, fn, direction=name, frame=fr + 1)


def build_furniture():
    # --- 철제 선반(창고 완성품 선반)
    def shelf(img, iso, fw=2, fh=1, h=30, items=("상자", "상자", "상자"), label=None):
        t = 0.1
        for (a, b) in ((0, 0), (fw - t, 0)):
            B(img, iso, a, b, t, t, 0, h, "철_어둠", rim=False)
        for lvl, zl in enumerate((1, 11, 21)):
            B(img, iso, 0, 0, fw, fh, zl, 2, "철_밝음", rim=False)
            col = items[lvl % len(items)]
            n = int(fw * 2)
            for k in range(n):
                hh = 6 + ((k * 3 + lvl) % 3)
                B(img, iso, 0.08 + k * (fw - 0.16) / n, 0.15, (fw - 0.16) / n - 0.06, fh - 0.35, zl + 2, hh,
                  col, rim=False)
        B(img, iso, 0, 0, fw, fh, 31, 2, "철_밝음", rim=False)
        for (a, b) in ((0, fh - t), (fw - t, fh - t)):
            B(img, iso, a, b, t, t, 0, h + 3, "철", rim=False)

    make_obj("집기/철제선반", 2, 1, 40, lambda i, s: shelf(i, s))
    make_obj("집기/완성품선반_SQLD", 2, 1, 40, lambda i, s: shelf(i, s, items=("공용_파랑", "공용_파랑_밝음", "상자")),
             subject="SQLD")
    make_obj("집기/완성품선반_컴활", 2, 1, 40, lambda i, s: shelf(i, s, items=("끝_초록", "끝_초록_글자", "상자")),
             subject="컴활")
    make_obj("집기/완성품선반_정처", 2, 1, 40,
             lambda i, s: shelf(i, s, items=("#8F7BE0", "#B9A9F2", "상자")), subject="정처")

    # --- 책장(책방)
    def bookshelf(img, iso):
        B(img, iso, 0.05, 0.1, 0.9, 0.6, 0, 30, "나무_어둠")
        cols = ["공용_파랑", "본공장_주황", "연구소_청록", "#8F7BE0", "승인_노랑", "실패_빨강_어둠", "끝_초록"]
        for lvl, zl in enumerate((3, 12, 21)):
            for k in range(5):
                B(img, iso, 0.12 + k * 0.16, 0.62, 0.13, 0.08, zl, 6 + (k + lvl) % 2,
                  cols[(k + lvl * 2) % len(cols)], outline=False, rim=False)
    make_obj("집기/책장", 1, 1, 36, bookshelf)

    # --- 서류 선반(접수)
    def docrack(img, iso):
        B(img, iso, 0.1, 0.2, 0.8, 0.6, 0, 16, "철")
        for k, z in enumerate((4, 9, 14)):
            B(img, iso, 0.15, 0.25, 0.7, 0.5, z, 2, "종이", rim=False)
    make_obj("집기/서류선반", 1, 1, 22, docrack)

    # --- 화이트보드(이젤)
    def whiteboard(img, iso, sample=False):
        legs(img, iso, 0.15, 0.4, 0.7, 0.2, 10)
        iso_box(img, iso, 0.05, 0.45, 0.9, 0.08, 8, 18, C("철_밝음"), C("화이트보드"), C("철"),
                outline=OL, rim=None)
        for k, (a, b, col) in enumerate(((0.15, 0.55, "공용_파랑"), (0.15, 0.7, "본공장_주황"),
                                         (0.15, 0.45, "철_어둠"))):
            paint_wall(img, iso, "뒤", 0.05 + a, 0.05 + b, 21 - 4 * k, 22 - 4 * k, C(col), pos=0.53)
        paint_wall(img, iso, "뒤", 0.68, 0.84, 17, 22, C("승인_노랑"), pos=0.53)
        paint_wall(img, iso, "뒤", 0.68, 0.84, 10, 15, C("#F4A7C0"), pos=0.53)
    make_obj("집기/화이트보드", 1, 1, 30, whiteboard)

    # --- 견본 상자 · 과정 상자
    def sample_box(img, iso):
        B(img, iso, 0.3, 0.3, 0.4, 0.4, 0, 6, "상자")
        B(img, iso, 0.35, 0.55, 0.3, 0.1, 2, 2, "연구소_청록", outline=False, rim=False)
    make_obj("집기/견본상자", 1, 1, 10, sample_box)

    def process_box(img, iso):
        B(img, iso, 0.25, 0.25, 0.5, 0.5, 0, 8, "상자")
        iso_line(img, iso, (0.5, 0.25), (0.5, 0.75), C("상자_테이프"), 8)
        paint_wall(img, iso, "뒤", 0.32, 0.5, 3, 6, C("본공장_주황"), pos=0.75)
    make_obj("집기/과정상자", 1, 1, 12, process_box, note="컨베이어 위에서 따라가는 과정 상자")

    # --- 벤치 · 자판기 · 화분
    def bench(img, iso):
        legs(img, iso, 0.1, 0.25, 1.8, 0.55, 6, col="철_어둠")
        B(img, iso, 0.05, 0.2, 1.9, 0.65, 6, 2, "나무")
        B(img, iso, 0.05, 0.08, 1.9, 0.12, 8, 7, "나무_어둠")
    make_obj("집기/벤치", 2, 1, 18, bench)

    def vending(img, iso):
        B(img, iso, 0.1, 0.15, 0.8, 0.75, 0, 30, "자판기")
        paint_wall(img, iso, "뒤", 0.18, 0.62, 13, 27, C("자판기_창"), pos=0.9)
        for zz in (24, 20, 16):
            paint_wall(img, iso, "뒤", 0.22, 0.58, zz, zz + 1, C("공용_파랑_어둠"), pos=0.9)
        for zz in (24, 20, 16):
            paint_wall(img, iso, "뒤", 0.7, 0.78, zz, zz + 1, C("본공장_주황"), pos=0.9)
        paint_wall(img, iso, "뒤", 0.2, 0.6, 3, 7, C("철_어둠"), pos=0.9)
    make_obj("집기/자판기", 1, 1, 36, vending)

    def plant(img, iso, big=False):
        B(img, iso, 0.32, 0.32, 0.36, 0.36, 0, 6, "화분")
        for (a, b, z, w, h) in ((0.3, 0.3, 6, 0.4, 6), (0.22, 0.4, 10, 0.3, 5), (0.45, 0.25, 11, 0.3, 6),
                                (0.38, 0.38, 15, 0.25, 5)):
            B(img, iso, a, b, w, w, z, h, "식물", rim=False, right=C("식물_어둠"))
    make_obj("집기/화분", 1, 1, 24, plant)

    def trash(img, iso):
        B(img, iso, 0.35, 0.35, 0.3, 0.3, 0, 8, "철")
    make_obj("집기/휴지통", 1, 1, 12, trash)

    # --- 녹화실 소품
    def camera(img, iso):
        for (a, b) in ((0.3, 0.3), (0.62, 0.35), (0.45, 0.62)):
            B(img, iso, a, b, 0.07, 0.07, 0, 14, "철_어둠", outline=False, rim=False)
        B(img, iso, 0.42, 0.4, 0.14, 0.14, 12, 6, "철_어둠", rim=False)
        B(img, iso, 0.32, 0.32, 0.38, 0.3, 18, 7, "화면_검정")
        B(img, iso, 0.42, 0.62, 0.18, 0.14, 20, 4, "철", rim=False)
        B(img, iso, 0.6, 0.36, 0.08, 0.08, 25, 1, "실패_빨강", outline=False, rim=False)
    make_obj("집기/카메라_삼각대", 1, 1, 30, camera)

    def light(img, iso):
        B(img, iso, 0.42, 0.42, 0.12, 0.12, 0, 24, "철_어둠", rim=False)
        B(img, iso, 0.2, 0.3, 0.6, 0.25, 22, 12, "종이")
    make_obj("집기/조명", 1, 1, 38, light)

    # --- 출고 팔레트
    def pallet(img, iso):
        B(img, iso, 0.05, 0.05, 0.9, 0.9, 0, 3, "나무")
        B(img, iso, 0.1, 0.1, 0.4, 0.4, 3, 8, "상자")
        B(img, iso, 0.52, 0.1, 0.38, 0.4, 3, 8, "상자")
        B(img, iso, 0.1, 0.52, 0.4, 0.38, 3, 8, "상자")
        B(img, iso, 0.3, 0.3, 0.4, 0.4, 11, 8, "상자")
        iso_line(img, iso, (0.5, 0.3), (0.5, 0.7), C("상자_테이프"), 19)
    make_obj("집기/팔레트_상자", 1, 1, 24, pallet)

    # --- 아나운서 줄 앞 의뢰함
    def voicebox(img, iso):
        B(img, iso, 0.44, 0.44, 0.12, 0.12, 0, 12, "철_어둠", rim=False)
        B(img, iso, 0.25, 0.3, 0.5, 0.4, 12, 8, "공용_파랑")
        paint_wall(img, iso, "뒤", 0.33, 0.67, 16, 17, C("글자_어두움"), pos=0.7)
    make_obj("집기/목소리_의뢰함", 1, 1, 24, voicebox)

    # --- 녹음 부스(뒤·앞 둘로 나눠 직원이 안에 들어간다)
    def booth_back(img, iso):
        B(img, iso, 0, 0, 2, 2, 0, 2, "#4A5675", rim=False)
        iso_box(img, iso, 0, 0, 2, 0.12, 2, 30, C("#8FA0C4"), C("#6F82AC"), C("#5A6B92"), outline=OL)
        iso_box(img, iso, 0, 0, 0.12, 2, 2, 30, C("#8FA0C4"), C("#6F82AC"), C("#5A6B92"), outline=OL)
        for k in range(4):
            paint_wall(img, iso, "뒤", 0.25 + 0.4 * k, 0.45 + 0.4 * k, 8, 26, C("#7E90B8"), pos=0.12)
    make_obj("집기/녹음부스_뒤", 2, 2, 36, booth_back, note="직원보다 먼저 그린다")

    def booth_front(img, iso):
        B(img, iso, 0.9, 0.9, 0.08, 0.08, 2, 16, "철_어둠", rim=False)          # 마이크 받침
        B(img, iso, 0.84, 0.84, 0.2, 0.2, 18, 4, "철_밝음")
        iso_box(img, iso, 0, 1.9, 2, 0.1, 2, 28, C("유리", 60), C("유리", 45), C("유리", 70), outline=None)
        iso_box(img, iso, 1.9, 0, 0.1, 2, 2, 28, C("유리", 60), C("유리", 45), C("유리", 70), outline=None)
        iso_box(img, iso, 1.88, 1.88, 0.12, 0.12, 0, 32, C("철_밝음"), C("유리_테"), C("철"), outline=OL)
        iso_box(img, iso, 0, 1.88, 2, 0.12, 30, 2, C("철_밝음"), C("유리_테"), C("철"), outline=OL)
        iso_box(img, iso, 1.88, 0, 0.12, 2, 30, 2, C("철_밝음"), C("유리_테"), C("철"), outline=OL)
        iso_box(img, iso, 0, 0, 2, 0.12, 30, 2, C("철_밝음"), C("유리_테"), C("철"), outline=OL)
        B(img, iso, 0.8, 0.0, 0.4, 0.14, 26, 4, "공용_파랑_밝음")              # 녹음 등
    make_obj("집기/녹음부스_앞", 2, 2, 40, booth_front, note="직원 다음에 그린다(유리)")

    # --- 발음 사전 책상
    def dict_desk(img, iso):
        z = bench_base(img, iso, 2, 1, top="나무_밝음")
        B(img, iso, 0.3, 0.25, 0.7, 0.5, z, 2, "공용_파랑_어둠")
        B(img, iso, 0.33, 0.28, 0.64, 0.44, z + 2, 1, "종이", rim=False)
        iso_line(img, iso, (0.65, 0.28), (0.65, 0.72), C("철_어둠"), z + 3)
        papers(img, iso, 1.3, 0.3, z, 3, w=0.4, d=0.3, col="승인_노랑_밝음")
    make_obj("집기/발음사전_책상", 2, 1, 26, dict_desk)

    # --- 안내 데스크
    def info_desk(img, iso):
        B(img, iso, 0, 0, 2, 1, 0, 14, "공용_파랑")
        B(img, iso, -0.05, -0.05, 2.1, 1.1, 14, 2, "종이")
        paint_wall(img, iso, "뒤", 0.1, 1.9, 5, 7, C("공용_파랑_밝음"), pos=1.0)
        B(img, iso, 1.35, 0.35, 0.4, 0.3, 16, 5, "철_밝음")
    make_obj("집기/안내데스크", 2, 1, 26, info_desk)

    # --- 대표 창구(사람 결재 창구, 세로 1×2, 창 쪽이 -x)
    def counter(img, iso):
        # 창이 +x 쪽(대기 줄 쪽)을 본다. 유리·결재 표지판은 뒤(-x) 쪽.
        B(img, iso, 0.0, 0, 0.8, 2, 0, 14, "나무_어둠")
        B(img, iso, -0.05, -0.05, 0.95, 2.1, 14, 2, "나무_밝음")
        B(img, iso, 0.06, 0.0, 0.1, 0.1, 16, 22, "철", rim=False)
        iso_box(img, iso, 0.08, 0.1, 0.06, 1.8, 16, 20, C("유리", 120), C("유리", 100), C("유리", 140),
                outline=None)
        B(img, iso, 0.04, -0.05, 0.14, 2.1, 36, 3, "철_밝음", rim=False)
        B(img, iso, 0.06, 0.5, 0.16, 1.0, 39, 7, "승인_노랑")                  # 결재 표지판
        B(img, iso, 0.06, 1.9, 0.1, 0.1, 16, 22, "철", rim=False)
        B(img, iso, 0.35, 0.3, 0.3, 0.5, 16, 2, "종이", rim=False)
        B(img, iso, 0.45, 1.3, 0.16, 0.16, 16, 4, "실패_빨강_어둠", rim=False)    # 도장
    make_obj("집기/대표창구", 1, 2, 54, counter)

    # --- 연구소 성숙도 소품
    def one_shelf(img, iso):
        legs(img, iso, 0.1, 0.25, 0.8, 0.5, 12)
        B(img, iso, 0.05, 0.2, 0.9, 0.6, 12, 2, "철_밝음")
        B(img, iso, 0.15, 0.3, 0.3, 0.35, 14, 6, "상자")
        B(img, iso, 0.52, 0.3, 0.3, 0.35, 14, 8, "연구소_청록_밝음")
    make_obj("집기/선반_한칸", 1, 1, 26, one_shelf, maturity="시범")

    def mini_conveyor(img, iso):
        legs(img, iso, 0.1, 0.15, 1.8, 0.7, 7, col="철_어둠")
        iso_box(img, iso, 0, 0.1, 2, 0.8, 7, 3, C("벨트"), C("철"), C("철_어둠"), outline=OL)
        iso_line(img, iso, (0, 0.16), (2, 0.16), C("연구소_청록"), 10)
        iso_line(img, iso, (0, 0.84), (2, 0.84), C("연구소_청록"), 10)
        B(img, iso, 0.3, 0.3, 0.35, 0.4, 10, 5, "상자")
        B(img, iso, 1.2, 0.3, 0.35, 0.4, 10, 5, "상자")
    make_obj("집기/컨베이어_소형", 2, 1, 22, mini_conveyor, maturity="양산")

    def construction(img, iso):
        B(img, iso, 0.2, 0.42, 0.07, 0.07, 0, 18, "철_어둠", rim=False)
        B(img, iso, 0.73, 0.42, 0.07, 0.07, 0, 18, "철_어둠", rim=False)
        iso_box(img, iso, 0.1, 0.45, 0.8, 0.07, 9, 11, C("종이"), C("승인_노랑"), C("승인_노랑_어둠"), outline=OL)
        for k in range(4):
            paint_wall(img, iso, "뒤", 0.14 + 0.2 * k, 0.24 + 0.2 * k, 10, 19, C("글자_어두움"), pos=0.52)
    make_obj("집기/공사예정_표지", 1, 1, 28, construction)

    def cone(img, iso):
        B(img, iso, 0.3, 0.3, 0.4, 0.4, 0, 2, "고깔", rim=False)
        B(img, iso, 0.38, 0.38, 0.24, 0.24, 2, 4, "고깔", rim=False)
        B(img, iso, 0.41, 0.41, 0.18, 0.18, 6, 2, "종이", rim=False)
        B(img, iso, 0.44, 0.44, 0.12, 0.12, 8, 3, "고깔", rim=False)
    make_obj("집기/고깔", 1, 1, 14, cone)

    # --- 그림자(직원 발밑)
    sh = Image.new("RGBA", (14, 6), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((0, 0, 13, 5), fill=(20, 24, 40, 70))
    add("집기/그림자", sh, (7, 3))


# ================================================================= 아이콘(9×9)
ICON_COLORS = {
    "k": "외곽선", "w": "#FFFFFF", "p": "종이", "o": "본공장_주황", "y": "승인_노랑", "g": "철",
    "G": "철_밝음", "b": "공용_파랑", "t": "연구소_청록", "r": "실패_빨강", "n": "나무_어둠", "N": "상자",
    "d": "벨트", "l": "화면_빛", "e": "끝_초록", "m": "#C04F8F", "v": "#8F7BE0",
}
ICONS = {
    "접수": ["..kkkkk..", "..kpppk..", "..kpdpk..", ".kkpppkk.", "kNNkkkNNk", "kNNNNNNNk", "kNNNNNNNk",
           "kkkkkkkkk"],
    "기획": ["...kkk...", "..kyyyk..", ".kyywyyk.", ".kyyyyyk.", ".kyyyyyk.", "..kyyyk..", "...kGk...",
           "...kgk...", "....k...."],
    "녹화": [".........", "kkkkkk...", "kddddk.kk", "kdlldkkdk", "kdlldkddk", "kddddkkdk", "kkkkkk.kk",
           "..k..k...", ".k....k.."],
    "집필": ["......kk.", ".....kok.", "....kook.", "...kook..", "..kook...", ".kNok....", ".kNk.....",
           "kdk......", "kk......."],
    "요약": ["kkkkkkkk.", "kppppppk.", "kpooppk..", "kppppppk.", "kpddpppk.", "kppppppk.", "kpdddppk.",
           "kppppppk.", "kkkkkkkk."],
    "아나운서": ["...kkk...", "..kGGGk..", "..kGdGk..", "..kGGGk..", ".k.kkk.k.", ".kk...kk.", "..kkkkk..",
             "....k....", "..kkkkk.."],
    "편집": [".k.....k.", "kGk...kGk", ".kGk.kGk.", "..kGkGk..", "...kok...", "..kokok..", ".kok.kok.",
           "kok...kok", ".k.....k."],
    "책방": [".........", "kkkk.kkkk", "kpppkpppk", "kpddkddpk", "kpppkpppk", "kpddkddpk", "kpppkpppk",
           "kbbbkbbbk", ".kkkkkkk."],
    "QA": ["..kkkk...", ".kwlllk..", "kwlllllk.", "kllllllk.", "kllllllk.", ".kllllk..", "..kkkkkk.",
           "......kkk", ".......kk"],
    "출고": [".........", "kkkkkk...", "kNNNNkkk.", "kNNNNkllk", "kNNNNkook", "kkkkkkkkk", ".kdk..kdk",
           "..k....k."],
    "창고": ["...kkkk..", "...kNNk..", "...kNNk..", ".kkkkkkk.", ".kNNkNNk.", ".kNNkNNk.", "kkkkkkkkk"],
    "안내 데스크": ["..kkkkk..", ".kbbbbbk.", "kbbwwwbbk", "kbbbbwbbk", "kbbbwwbbk", "kbbbwbbbk", "kbbbbbbbk",
               ".kbbwbbk.", "..kkkkk.."],
    "대표 창구": ["...kkk...", "...kyk...", "...kyk...", "..kkykk..", ".kyyyyyk.", "kkkkkkkkk", "kooooooook",
              "kkkkkkkkk"],
    "마케팅실": [".......k.", ".....kkk.", "..kkkwwk.", "kkwwwwwk.", "kdkwwwwk.", "kkwwwwwk.", "..kkkwwk.",
             "...k.kkk.", "...k...k."],
    "쇼츠기획팀": [".kkkkkk..", ".kddddk..", ".kdwddk..", ".kdwwdk..", ".kdwddk..", ".kddddk..", ".kddddk..",
              ".kkGGkk..", ".kkkkkk.."],
    "게임기획팀": [".........", "..kkkkk..", ".kGGGGGk.", "kGdGGGoGk", "kdddGbGGk", "kGdGGGGGk", "kGGkkkGGk",
              ".kk...kk."],
    "새 팀": ["....k....", "...kok...", "...kwk...", "..koook..", "..kwwwk..", ".kooooook", "kkkkkkkkk"],
}
ICONS["아나운서실"] = ICONS["아나운서"]


def icon_img(rows):
    h = len(rows)
    img = Image.new("RGBA", (9, 9), (0, 0, 0, 0))
    p = img.load()
    y0 = (9 - h) // 2
    for y, row in enumerate(rows):
        for x, ch in enumerate(row[:9]):
            if ch != ".":
                p[x, y + y0] = C(ICON_COLORS[ch])
    return img


def build_icons():
    for name, rows in ICONS.items():
        add(f"아이콘/{name}", icon_img(rows))
    # 상태 아이콘
    def badge(col, glyph):
        img = Image.new("RGBA", (9, 9), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((0, 0, 8, 8), fill=C(col), outline=OL)
        p = img.load()
        for (x, y) in glyph:
            p[x, y] = (255, 255, 255, 255)
        return img
    add("아이콘/상태_실패", badge("실패_빨강", [(4, 2), (4, 3), (4, 4), (4, 6)]))
    add("아이콘/상태_끝", badge("끝_초록", [(2, 4), (3, 5), (4, 6), (5, 5), (6, 4), (6, 3), (5, 4)]))
    add("아이콘/상태_승인", badge("승인_노랑_어둠", [(3, 2), (4, 2), (5, 2), (4, 3), (4, 4), (2, 5), (3, 5), (4, 5),
                                              (5, 5), (6, 5), (2, 6), (6, 6)]))
    # 머리 위 빨간 !
    ex = Image.new("RGBA", (7, 11), (0, 0, 0, 0))
    d = ImageDraw.Draw(ex)
    d.rectangle((1, 0, 5, 10), fill=OL)
    d.rectangle((0, 1, 6, 9), fill=OL)
    d.rectangle((2, 1, 4, 6), fill=C("실패_빨강"))
    d.rectangle((1, 2, 5, 5), fill=C("실패_빨강"))
    d.rectangle((2, 8, 4, 9), fill=C("실패_빨강"))
    add("아이콘/머리위_느낌표", ex, (3, 10), note="실패: 직원 머리 위")


# ================================================================= 문패·배지
ZONE_ACCENT = {"본공장": "본공장_주황", "공용": "공용_파랑", "연구소": "연구소_청록"}


def nine_src(fill, border, accent=None, radius=1, bw=1, size=12):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, size - 1, size - 1), radius=radius + bw, fill=C(border))
    d.rounded_rectangle((bw, bw, size - 1 - bw, size - 1 - bw), radius=radius, fill=C(fill))
    if accent:
        d.rectangle((bw, bw + 1, bw + 1, size - 2 - bw), fill=C(accent))
    return img


def nine_render(src, w, h, inset):
    """9-슬라이스 상자를 w×h 로 늘린다(가장자리는 반복)."""
    l, t, r, b = inset
    sw, sh = src.size
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    def tile(box, dst):
        piece = src.crop(box)
        pw, ph = piece.size
        dx0, dy0, dx1, dy1 = dst
        for y in range(dy0, dy1, ph):
            for x in range(dx0, dx1, pw):
                cw, ch = min(pw, dx1 - x), min(ph, dy1 - y)
                out.paste(piece.crop((0, 0, cw, ch)), (x, y))
    tile((0, 0, l, t), (0, 0, l, t))
    tile((sw - r, 0, sw, t), (w - r, 0, w, t))
    tile((0, sh - b, l, sh), (0, h - b, l, h))
    tile((sw - r, sh - b, sw, sh), (w - r, h - b, w, h))
    tile((l, 0, sw - r, t), (l, 0, w - r, t))
    tile((l, sh - b, sw - r, sh), (l, h - b, w - r, h))
    tile((0, t, l, sh - b), (0, t, l, h - b))
    tile((sw - r, t, sw, sh - b), (w - r, t, w, h - b))
    tile((l, t, sw - r, sh - b), (l, t, w - r, h - b))
    return out


BADGE_COLORS = {"연구": "#CDBDF6", "시범": "#FFD58A", "양산": "#9EE6B8"}


def badge_img(label):
    w = text_w(label, "7") + 6
    img = nine_render(nine_src(BADGE_COLORS[label], "외곽선", radius=1, size=8), w, 11, (3, 3, 3, 3))
    draw_text(img, (3, 1), label, "7", C("글자_어두움"))
    return img


def build_signs():
    for zone, acc in ZONE_ACCENT.items():
        add(f"문패/판_{zone}", nine_src("문패_판", "외곽선", accent=acc), slice9=[4, 4, 4, 4],
            note="9-슬라이스. 왼쪽 2px 줄 = 구역 강조색")
    for b in ("연구", "시범", "양산"):
        add(f"문패/배지_{b}", badge_img(b))
    add("문패/선반표", nine_src("종이", "외곽선", radius=0, size=8), slice9=[3, 3, 3, 3])
    add("문패/판_활성", nine_src("#FFF1E2", "본공장_주황_어둠", radius=1, bw=2, size=12), slice9=[4, 4, 4, 4],
        note="지금 일하는 실의 문패(주황 굵은 테)")


ICON_ALIAS = {"아나운서실": "아나운서", "안내": "안내 데스크"}


def icon_for(name):
    n = name.replace("부라인 ", "")
    n = ICON_ALIAS.get(n, n)
    if f"아이콘/{n}" in SPRITES:
        return SPRITES[f"아이콘/{n}"]["img"]
    if name == "빈 실":
        return SPRITES["아이콘/새 팀"]["img"]
    return SPRITES["아이콘/마케팅실"]["img"]


def sign_img(name, zone, badge=None, icon=True, kind="9", active=False):
    """실 문패: 아이콘 + 실 이름 (+ 연구소 성숙도 배지). kind = 글꼴(9: 10px, 11: 12px)."""
    from fx_core import FONT_PX
    fpx = FONT_PX[kind]
    tw = text_w(name, kind)
    w = 5 + (11 if icon else 0) + tw + 5
    if badge:
        bimg = SPRITES[f"문패/배지_{badge}"]["img"]
        w += bimg.width + 3
    h = fpx + 5
    src = SPRITES["문패/판_활성"]["img"] if active else SPRITES[f"문패/판_{zone}"]["img"]
    img = nine_render(src, w, h, (4, 4, 4, 4))
    x = 5
    iy = (h - 9) // 2
    if icon:
        ImageDraw.Draw(img).rectangle((x - 1, iy - 1, x + 9, iy + 9), fill=C("#E9EDF3"))
        img.alpha_composite(icon_for(name), (x, iy))
        x += 11
    draw_text(img, (x, 2), name, kind, C("문패_글자"))
    x += tw + 3
    if badge:
        img.alpha_composite(bimg, (x, (h - bimg.height) // 2))
    return img


# ================================================================= 말풍선
BUBBLE_KINDS = {
    "일반": ("일반_바탕", "일반_테", 1, "본공장_주황"),
    "승인 요청": ("승인_바탕", "승인_테", 1, "승인_노랑_어둠"),
    "실패": ("실패_바탕", "실패_테", 2, "실패_빨강"),
    "끝": ("끝_바탕", "끝_테", 1, "끝_초록"),
}


def build_bubbles():
    for kind, (fill, border, bw, bar) in BUBBLE_KINDS.items():
        add(f"말풍선/{kind}_9칸", nine_src(fill, border, radius=2, bw=bw, size=12), slice9=[4, 4, 4, 4])
        tail = Image.new("RGBA", (7, 5), (0, 0, 0, 0))
        p = tail.load()
        for y in range(5):
            for x in range(7):
                hw = 3 - y * 3 / 4.0
                if abs(x - 3) <= hw + 0.01:
                    edge = abs(x - 3) > hw - bw or y >= 4 - (bw - 1)
                    p[x, y] = C(border) if edge else C(fill)
        for x in range(7):
            if p[x, 0][3]:
                p[x, 0] = C(fill)
        add(f"말풍선/{kind}_꼬리", tail, (3, 4), note="말풍선 아래 가운데에 붙임")
        fillimg = Image.new("RGBA", (1, 3), C(bar))
        add(f"말풍선/진행막대_채움_{kind}", fillimg, note="가로로 반복")
    track = nine_src("진행_틀", "외곽선", radius=0, size=6)
    add("말풍선/진행막대_틀", track, slice9=[2, 2, 2, 2])


def bubble_img(kind, lines, progress=None, font_kind="9"):
    from fx_core import FONT_PX
    lh = FONT_PX[font_kind] + 1
    fill, border, bw, bar = BUBBLE_KINDS[kind]
    icon = {"실패": "아이콘/상태_실패", "끝": "아이콘/상태_끝", "승인 요청": "아이콘/상태_승인"}.get(kind)
    tw = max(text_w(s, font_kind) for s in lines)
    iw = 11 if icon else 0
    w = tw + iw + 10
    h = 6 + lh * len(lines) + (7 if progress is not None else 0) + 1
    body = nine_render(SPRITES[f"말풍선/{kind}_9칸"]["img"], w, h, (4, 4, 4, 4))
    if icon:
        body.alpha_composite(SPRITES[icon]["img"], (5, 3 + (lh - 9) // 2))
    for k, s in enumerate(lines):
        draw_text(body, (5 + iw, 3 + lh * k), s, font_kind, C("글자"))
    if progress is not None:
        y = 4 + lh * len(lines)
        bx0, bx1 = 5, w - 5
        tr = nine_render(SPRITES["말풍선/진행막대_틀"]["img"], bx1 - bx0, 5, (2, 2, 2, 2))
        body.alpha_composite(tr, (bx0, y))
        fw = int((bx1 - bx0 - 2) * progress)
        if fw > 0:
            body.alpha_composite(Image.new("RGBA", (fw, 3), C(bar)), (bx0 + 1, y + 1))
    tail = SPRITES[f"말풍선/{kind}_꼬리"]["img"]
    out = Image.new("RGBA", (w, h + tail.height - 1), (0, 0, 0, 0))
    out.alpha_composite(body, (0, 0))
    out.alpha_composite(tail, (w // 2 - 3, h - 1))
    return out, (w // 2, out.height - 1)


def build_all():
    build_tiles()
    build_walls()
    build_benches()
    build_conveyors()
    build_furniture()
    build_icons()
    build_signs()
    build_bubbles()
