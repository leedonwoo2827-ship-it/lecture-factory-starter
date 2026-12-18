#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
「강의 공장」 관제 화면 — 공통 도구(색표·글꼴·아이소메트릭 그리기)

실행:  python3 src/build_factory.py
결과:  out/ 폴더에 시안 PNG 2장, 스프라이트 시트 PNG + 좌표 JSON, 색표, 부품 미리보기, 배치 JSON

모든 그림은 이 스크립트가 픽셀 단위로 새로 그린다(외부 이미지·게임 에셋 없음).
글꼴: 갈무리(Galmuri, SIL OFL 1.1) — fonts/ 폴더.
규격: 아이소메트릭 2:1, 바닥 타일 32×16, 캐릭터 16×24, 1배로 그린 뒤 화면에서 2배.
"""
import json
import math
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, "fonts") if os.path.isdir(os.path.join(ROOT, "fonts")) else os.path.join(ROOT, "_fonts")
OUT = os.path.join(ROOT, "out")

SCALE = 2           # 화면 확대 배율(정수)
TILE_W, TILE_H = 32, 16
CHAR_W, CHAR_H = 16, 24
WALL_H = 40         # 벽 높이(1배 px)
PART_H = 14         # 칸막이 높이

# ---------------------------------------------------------------- 색표
PALETTE = {
    "화면": {
        "배경": "#F7F3EA",
        "지도_바탕": "#F1ECE1",
        "패널": "#FFFFFF",
        "패널_보조": "#F8F5EF",
        "패널_테두리": "#E2DCCF",
        "윗줄": "#FFFFFF",
        "글자_기본": "#2F333B",
        "글자_보조": "#5E6470",
        "글자_어두움": "#1A1F2E",
        "사용자_말풍선": "#FDEBD8",
        "입력칸": "#F8F5EF",
    },
    "강조": {
        "본공장_주황": "#F08A24",
        "본공장_주황_어둠": "#B8600E",
        "본공장_주황_밝음": "#FFB463",
        "공용_파랑": "#3D7BE8",
        "공용_파랑_어둠": "#2756B0",
        "공용_파랑_밝음": "#7FA9FF",
        "공용_파랑_글자": "#2558C4",
        "연구소_청록": "#22A99A",
        "연구소_청록_어둠": "#157A70",
        "연구소_청록_밝음": "#62D6C8",
        "승인_노랑": "#F5C542",
        "승인_노랑_어둠": "#B8890F",
        "승인_노랑_밝음": "#FFE7A0",
        "실패_빨강": "#E5484D",
        "실패_빨강_어둠": "#A8282D",
        "끝_초록": "#2E9E68",
        "끝_초록_밝음": "#D3F5E0",
        "끝_초록_글자": "#1F7A4F",
        "본공장_주황_글자": "#A8530A",
        "연구소_청록_글자": "#0F7368",
        "승인_노랑_글자": "#8A6508",
        "실패_빨강_글자": "#B42328",
    },
    "바닥": {
        "본공장_콘크리트": "#DCDFE3",
        "본공장_콘크리트_점": "#CFD3D8",
        "본공장_콘크리트_밝은점": "#E8EAED",
        "본공장_줄눈": "#C8CCD2",
        "통로_콘크리트": "#E6E3DC",
        "통로_점": "#D9D4CA",
        "통로_줄눈": "#D3CDC1",
        "대기마당_나무": "#DDB585",
        "대기마당_나무_결": "#C99E6B",
        "대기마당_나무_밝음": "#EAC99F",
        "연구소_청록바닥": "#C2EBE3",
        "연구소_청록바닥_줄": "#ACDFD6",
        "공용_바닥": "#D2DAE6",
        "공용_바닥_줄": "#C0CADA",
    },
    "벽": {
        "뒷벽": "#EDF0F4",
        "왼벽": "#D2D7DF",
        "벽_윗면": "#FAFBFC",
        "벽_창": "#9DCBEA",
        "벽_창_밝음": "#CFE8F8",
        "셔터": "#8E97A6",
        "셔터_줄": "#737C8C",
        "유리": "#A6D7F2",
        "유리_테": "#6E7C92",
    },
    "집기": {
        "외곽선": "#1B1F2E",
        "철_밝음": "#B9C1CD",
        "철": "#8C96A6",
        "철_어둠": "#5E6878",
        "합판": "#DCC49C",
        "합판_어둠": "#B89E74",
        "나무": "#C88B52",
        "나무_어둠": "#9C6634",
        "나무_밝음": "#E0A96E",
        "상자": "#D6A867",
        "상자_어둠": "#AE8448",
        "상자_테이프": "#EED9AE",
        "벨트": "#3A3F4B",
        "벨트_롤러": "#5B6270",
        "화면_검정": "#2B3245",
        "화면_빛": "#77C8FF",
        "종이": "#F7F7F2",
        "식물": "#4FA65B",
        "식물_어둠": "#2F7A3E",
        "화분": "#B5653A",
        "자판기": "#E9ECF1",
        "자판기_창": "#7FB0FF",
        "화이트보드": "#F4F6F9",
        "고깔": "#F08A24",
    },
    "피부": {"피부1": "#F6D2B3", "피부1_그늘": "#E0AF8D", "피부2": "#E8B892",
             "피부2_그늘": "#C9926C", "피부3": "#C68C61", "피부3_그늘": "#A46C44"},
    "머리": {"검정": "#2B2A33", "진갈색": "#4A3428", "갈색": "#7A4E2D", "적갈색": "#8E3B2A",
             "모래색": "#C9A46A", "회색": "#9AA0A8", "남흑색": "#2E3A5C"},
    "말풍선": {
        "일반_바탕": "#FFFFFF", "일반_테": "#1B1F2E",
        "승인_바탕": "#FFE7A0", "승인_테": "#8A6508",
        "실패_바탕": "#FFFFFF", "실패_테": "#E5484D",
        "끝_바탕": "#D3F5E0", "끝_테": "#1F7A4F",
        "글자": "#1E2333",
        "진행_틀": "#D9DDE5",
        "문패_판": "#FFFFFF", "문패_글자": "#2F333B",
    },
}


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


_FLAT = {}
for _g, _d in PALETTE.items():
    for _k, _v in _d.items():
        _FLAT[_k] = _v


def C(name, a=255):
    """색 이름 → RGBA"""
    h = _FLAT.get(name, name)
    return hexrgb(h) + (a,)


def shade(rgba, f):
    r, g, b, a = rgba
    if f < 1:
        return (int(r * f), int(g * f), int(b * f), a)
    return (min(255, int(r + (255 - r) * (f - 1))), min(255, int(g + (255 - g) * (f - 1))),
            min(255, int(b + (255 - b) * (f - 1))), a)


# ---------------------------------------------------------------- 대비 계산(WCAG)
def _lin(c):
    c = c / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(h):
    r, g, b = hexrgb(h) if isinstance(h, str) else h[:3]
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a, b):
    la, lb = luminance(_FLAT.get(a, a)), luminance(_FLAT.get(b, b))
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# ---------------------------------------------------------------- 글꼴
FONT_FILES = {"7": "Galmuri7.ttf", "9": "Galmuri9.ttf", "11": "Galmuri11.ttf", "11B": "Galmuri11-Bold.ttf"}
FONT_PX = {"7": 8, "9": 10, "11": 12, "11B": 12}
_font_cache = {}
FONT_FALLBACK_USED = []


def font(kind, mult=1):
    key = (kind, mult)
    if key not in _font_cache:
        path = os.path.join(FONT_DIR, FONT_FILES[kind])
        try:
            _font_cache[key] = ImageFont.truetype(path, FONT_PX[kind] * mult)
        except OSError:
            FONT_FALLBACK_USED.append(kind)
            _font_cache[key] = ImageFont.truetype(
                "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", FONT_PX[kind] * mult)
    return _font_cache[key]


def text_w(s, kind, mult=1):
    return int(round(font(kind, mult).getlength(s)))


def draw_text(img, xy, s, kind, color, mult=1):
    d = ImageDraw.Draw(img)
    d.fontmode = "1"           # 안티에일리어싱 끔 → 픽셀 그대로
    d.text(xy, s, font=font(kind, mult), fill=color)


# ---------------------------------------------------------------- 아이소메트릭 도구
class Iso:
    """격자점 (x, y, z) → 화면 좌표. 타일 (x, y)의 위 꼭짓점이 격자점 (x, y)."""

    def __init__(self, ox, oy):
        self.ox, self.oy = ox, oy

    def pt(self, x, y, z=0):
        return (self.ox + (x - y) * 16, self.oy + (x + y) * 8 - z)

    def uv(self, px, py):
        cx, cy = px + 0.5 - self.ox, py + 0.5 - self.oy
        return ((cx / 16 + cy / 8) / 2, (cy / 8 - cx / 16) / 2)


def outline_layer(layer, color, only_outer=True):
    """불투명 픽셀 둘레(상하좌우)에 1px 외곽선."""
    w, h = layer.size
    src = layer.load()
    out = layer.copy()
    dst = out.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3] == 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] > 0:
                        dst[x, y] = color
                        break
    return out


def iso_box(img, iso, fx, fy, fw, fh, z0, hz, top, left, right, outline=None, rim=None):
    """발자국 (fx,fy,fw,fh) 타일, 바닥에서 z0 위, 높이 hz px 상자를 img 위에 그린다.
    면: 윗면/왼쪽 앞면(+y 쪽)/오른쪽 앞면(+x 쪽). 픽셀 중심 샘플링이라 계단이 정확히 2:1."""
    W, H = img.size
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = layer.load()
    face = {}
    corners = [iso.pt(fx, fy), iso.pt(fx + fw, fy), iso.pt(fx + fw, fy + fh), iso.pt(fx, fy + fh)]
    x0 = max(0, int(math.floor(min(c[0] for c in corners))) - 1)
    x1 = min(W, int(math.ceil(max(c[0] for c in corners))) + 1)
    y0 = max(0, int(math.floor(min(c[1] for c in corners))) - z0 - hz - 1)
    y1 = min(H, int(math.ceil(max(c[1] for c in corners))) - z0 + 1)
    bx = iso.pt(fx + fw, fy + fh)[0]
    eps = 1e-9
    for py in range(y0, y1):
        for pxx in range(x0, x1):
            for z in range(z0 + hz, z0 - 1, -1):
                u, v = iso.uv(pxx, py + z)
                if fx - eps <= u < fx + fw - eps and fy - eps <= v < fy + fh - eps:
                    if z == z0 + hz:
                        px[pxx, py] = top
                        face[(pxx, py)] = "t"
                    else:
                        px[pxx, py] = left if pxx + 0.5 < bx else right
                        face[(pxx, py)] = "s"
                    break
    if rim is not None:
        for (a, b), f in list(face.items()):
            if f == "t":
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if face.get((a + dx, b + dy)) != "t":
                        px[a, b] = rim
                        break
    if outline is not None:
        layer = outline_layer(layer, outline)
    img.alpha_composite(layer)
    return layer


def iso_flat(img, iso, fx, fy, fw, fh, color, z=0):
    """바닥에 붙은 납작한 마름모(두께 0)."""
    W, H = img.size
    px = img.load()
    corners = [iso.pt(fx, fy, z), iso.pt(fx + fw, fy, z), iso.pt(fx + fw, fy + fh, z), iso.pt(fx, fy + fh, z)]
    x0 = max(0, int(min(c[0] for c in corners)) - 1)
    x1 = min(W, int(max(c[0] for c in corners)) + 1)
    y0 = max(0, int(min(c[1] for c in corners)) - 1)
    y1 = min(H, int(max(c[1] for c in corners)) + 1)
    for py in range(y0, y1):
        for pxx in range(x0, x1):
            u, v = iso.uv(pxx, py + z)
            if fx <= u < fx + fw and fy <= v < fy + fh:
                if color[3] == 255:
                    px[pxx, py] = color
                else:
                    a = color[3] / 255
                    o = px[pxx, py]
                    px[pxx, py] = (int(o[0] * (1 - a) + color[0] * a), int(o[1] * (1 - a) + color[1] * a),
                                   int(o[2] * (1 - a) + color[2] * a), max(o[3], color[3]))


def iso_line(img, iso, a, b, color, z=0):
    d = ImageDraw.Draw(img)
    pa, pb = iso.pt(a[0], a[1], z), iso.pt(b[0], b[1], z)
    d.line([(round(pa[0]), round(pa[1])), (round(pb[0]), round(pb[1]))], fill=color)


def paint_wall(img, iso, plane, u0, u1, z0, z1, color, pos=0.0):
    """벽면 위 사각형 칠하기. plane='뒤'(y=pos 면, u=x) 또는 '왼'(x=pos 면, u=y)."""
    W, H = img.size
    px = img.load()
    if plane == "뒤":
        pa, pb = iso.pt(u0, pos), iso.pt(u1, pos)
    else:
        pa, pb = iso.pt(pos, u1), iso.pt(pos, u0)
    xa, xb = int(math.floor(min(pa[0], pb[0]))), int(math.ceil(max(pa[0], pb[0])))
    for pxx in range(max(0, xa), min(W, xb)):
        cx = pxx + 0.5 - iso.ox
        if plane == "뒤":
            u = cx / 16 + pos
            gy = iso.oy + (u + pos) * 8
        else:
            u = pos - cx / 16
            gy = iso.oy + (pos + u) * 8
        if not (u0 <= u < u1):
            continue
        for z in range(int(z0), int(z1)):
            py = int(math.floor(gy - z - 0.5))
            if 0 <= py < H:
                px[pxx, py] = color


def sheared_text(s, kind, color, direction):
    """벽에 붙일 글자: direction='뒤'는 오른쪽으로 갈수록 내려가고, '왼'은 올라간다."""
    w = text_w(s, kind) + 2
    h = FONT_PX[kind] + 3
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw_text(base, (1, 0), s, kind, color)
    out = Image.new("RGBA", (w, h + w // 2 + 2), (0, 0, 0, 0))
    for x in range(w):
        col = base.crop((x, 0, x + 1, h))
        off = (x // 2) if direction == "뒤" else (w // 2 - x // 2)
        out.paste(col, (x, off))
    return out
