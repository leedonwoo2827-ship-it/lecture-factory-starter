"""2차 수정에서 늘어난 부품: 실 벽(반벽·턱), 문 앞 매트, 정문 통로 화살표, 빈 실(공사 예정), 발밑 강조."""
from PIL import Image, ImageDraw

from fx_core import C, iso_box, iso_flat, shade
import fx_art
from fx_art import make_obj, add, tile_canvas, tile_mask_pixels, B, OL

HALF_WALL_H = 18   # 실 벽(반벽) 높이. 마당이 들여다보이게 낮게.
CURB_H = 5         # 앞쪽 턱 높이
ZONES = {"본공장": ("본공장_주황", "본공장_콘크리트"), "공용": ("공용_파랑", "공용_바닥"),
         "연구소": ("연구소_청록", "연구소_청록바닥")}


def build_walls2():
    for zone, (acc, floor) in ZONES.items():
        def back(img, iso, acc=acc):
            iso_box(img, iso, 0, 0, 1, 0.16, 0, HALF_WALL_H, C(acc), C("뒷벽"), C("왼벽"), outline=OL)
        make_obj(f"벽/반벽_{zone}_↗", 1, 0.16, HALF_WALL_H + 4, back,
                 note="실의 −y 변(타일 윗변)에 세우는 반벽. 윗면 = 구역 강조색", edge="↗")

        def left(img, iso, acc=acc):
            iso_box(img, iso, 0, 0, 0.16, 1, 0, HALF_WALL_H, C(acc), C("뒷벽"), C("왼벽"), outline=OL)
        make_obj(f"벽/반벽_{zone}_↖", 0.16, 1, HALF_WALL_H + 4, left,
                 note="실의 −x 변(타일 왼변)에 세우는 반벽", edge="↖")

        def curb_sw(img, iso, acc=acc):
            iso_box(img, iso, 0, 0.86, 1, 0.14, 0, CURB_H, C(acc), C("뒷벽"), C("왼벽"), outline=OL)
        make_obj(f"벽/턱_{zone}_↙", 1, 1, CURB_H + 4, curb_sw, note="실의 +y 변(앞)에 두는 낮은 턱", edge="↙")

        def curb_se(img, iso, acc=acc):
            iso_box(img, iso, 0.86, 0, 0.14, 1, 0, CURB_H, C(acc), C("뒷벽"), C("왼벽"), outline=OL)
        make_obj(f"벽/턱_{zone}_↘", 1, 1, CURB_H + 4, curb_se, note="실의 +x 변(앞)에 두는 낮은 턱", edge="↘")

        # 문 앞 매트(문 칸 안쪽 바닥)
        img, iso = tile_canvas()
        p = img.load()
        for px, py, u, v in tile_mask_pixels(iso):
            if 0.14 < u < 0.86 and 0.14 < v < 0.86:
                inner = 0.22 < u < 0.78 and 0.22 < v < 0.78
                p[px, py] = shade(C(floor), 0.9) if inner else C(acc)
        add(f"바닥/문앞_{zone}", img, (16, 0), footprint=[1, 1], note="문 칸 안쪽 바닥 매트")


def build_gate_tiles():
    for d in ("↗", "↘", "↙", "↖"):
        img, iso = tile_canvas()
        base = fx_art.SPRITES["바닥/통로_콘크리트"]["img"]
        img.alpha_composite(base)
        p = img.load()
        for px, py, u, v in tile_mask_pixels(iso):
            # 화살 방향 좌표 t(앞으로), s(옆으로)
            t, s = {"↗": (1 - v, u), "↙": (v, u), "↘": (u, v), "↖": (1 - u, v)}[d]
            for c in (0.38, 0.68):
                if abs((t - c) + abs(s - 0.5) * 0.9) < 0.07 and abs(s - 0.5) < 0.3:
                    p[px, py] = C("#BDB5A6")
        add(f"바닥/통로_화살표_{d}", img, (16, 0), footprint=[1, 1], note="정문 통로: 마당 쪽으로 가는 방향")


def _tape(img, iso, fw, fh, inset=0.1, width=0.12, seg=0.5):
    """노랑·검정 공사 테이프 테두리(바닥)."""
    cols = (C("승인_노랑"), C("글자_어두움"))
    k = 0
    x = 0.0
    while x < fw - 1e-6:
        w = min(seg, fw - x)
        iso_flat(img, iso, x, inset, w, width, cols[k % 2])
        iso_flat(img, iso, x, fh - inset - width, w, width, cols[(k + 1) % 2])
        x += seg
        k += 1
    y = 0.0
    k = 0
    while y < fh - 1e-6:
        h = min(seg, fh - y)
        iso_flat(img, iso, inset, y, width, h, cols[k % 2])
        iso_flat(img, iso, fw - inset - width, y, width, h, cols[(k + 1) % 2])
        y += seg
        k += 1


def _cone(img, iso, cx, cy):
    B(img, iso, cx - 0.2, cy - 0.2, 0.4, 0.4, 0, 2, "고깔", rim=False)
    B(img, iso, cx - 0.12, cy - 0.12, 0.24, 0.24, 2, 4, "고깔", rim=False)
    B(img, iso, cx - 0.09, cy - 0.09, 0.18, 0.18, 6, 2, "종이", rim=False)
    B(img, iso, cx - 0.06, cy - 0.06, 0.12, 0.12, 8, 3, "고깔", rim=False)


def build_empty_room():
    for tag, fw, fh in (("가로", 6, 5), ("세로", 5, 6)):
        def draw(img, iso, fw=fw, fh=fh):
            iso_flat(img, iso, 0, 0, fw, fh, C("#ECE9E2"))
            # 옅은 사선 빗금
            px = img.load()
            W, H = img.size
            for yy in range(H):
                for xx in range(W):
                    u, v = iso.uv(xx, yy)
                    if 0 <= u < fw and 0 <= v < fh and int((u + v) * 3) % 4 == 0:
                        px[xx, yy] = C("#E1DDD4")
            _tape(img, iso, fw, fh)
            # 앞으로 세울 벽 골조(뒤 두 변)
            for (x, y) in ((0, 0), (fw - 0.12, 0), (0, fh - 0.12)):
                B(img, iso, x, y, 0.12, 0.12, 0, 16, "철", rim=False)
            iso_box(img, iso, 0, 0, fw, 0.1, 14, 2, C("철_밝음"), C("철"), C("철_어둠"), outline=OL)
            iso_box(img, iso, 0, 0, 0.1, fh, 14, 2, C("철_밝음"), C("철"), C("철_어둠"), outline=OL)
            # 고깔 네 개, 가운데 공사 예정 판
            for (cx, cy) in ((0.7, fh - 0.7), (fw - 0.7, fh - 0.7), (fw - 0.7, 0.8), (1.0, 0.9)):
                _cone(img, iso, cx, cy)
            mx, my = fw / 2 - 0.5, fh / 2 - 0.6
            B(img, iso, mx + 0.1, my + 0.42, 0.07, 0.07, 0, 18, "철_어둠", rim=False)
            B(img, iso, mx + 0.83, my + 0.42, 0.07, 0.07, 0, 18, "철_어둠", rim=False)
            iso_box(img, iso, mx, my + 0.45, 1.0, 0.07, 9, 11, C("종이"), C("승인_노랑"), C("승인_노랑_어둠"),
                    outline=OL)
            from fx_core import paint_wall
            for k in range(5):
                paint_wall(img, iso, "뒤", mx + 0.06 + 0.2 * k, mx + 0.15 + 0.2 * k, 10, 19, C("글자_어두움"),
                           pos=my + 0.52)
        make_obj(f"실/빈실_공사예정_{tag}", fw, fh, 26, draw,
                 note=f"빈 실(공사 예정). 다음에 붙을 자리에 미리 놓는다. 발자국 {fw}×{fh}")


def build_highlight():
    img = Image.new("RGBA", (22, 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, 21, 11), fill=C("본공장_주황_어둠"))
    d.ellipse((2, 2, 19, 9), fill=C("본공장_주황"))
    d.ellipse((4, 3, 17, 8), fill=(0, 0, 0, 0))
    add("집기/발밑_강조", img, (11, 6), note="지금 일하는 직원 발밑 표시(그림자 대신)")


def build_all2():
    build_walls2()
    build_gate_tiles()
    build_empty_room()
    build_highlight()
