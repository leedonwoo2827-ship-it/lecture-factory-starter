"""1920×1080 관제 화면(밝은 테마). 대화 패널 펼침/접음, 보기 전용."""
from PIL import Image, ImageDraw

from fx_core import C, draw_text, text_w
from fx_art import SPRITES

W, H = 1920, 1080
T1, T2, TB = "글자_기본", "글자_보조", "글자_어두움"


def up(img, k=2):
    return img.resize((img.width * k, img.height * k), Image.NEAREST)


def _rect(img, box, fill, outline=None, width=2):
    ImageDraw.Draw(img).rectangle(box, fill=fill, outline=outline, width=width)


def _wrap(s, kind, mult, maxw):
    out, cur = [], ""
    for word in s.split(" "):
        cand = (cur + " " + word).strip()
        if text_w(cand, kind, mult) <= maxw:
            cur = cand
        else:
            if cur:
                out.append(cur)
            cur = word
    if cur:
        out.append(cur)
    return out


def _tri(img, x, y, size, direction, color):
    d = ImageDraw.Draw(img)
    if direction == "right":
        d.polygon([(x, y), (x + size, y + size), (x, y + size * 2)], fill=color)
    else:
        d.polygon([(x + size, y), (x, y + size), (x + size, y + size * 2)], fill=color)


def _chip(scr, x, y, label, bg, fg, kind="11B", pad=10, border=None):
    w = text_w(label, kind, 2) + pad * 2
    _rect(scr, (x, y, x + w, y + 34), C(bg), C(border) if border else None, 2)
    draw_text(scr, (x + pad, y + 5), label, kind, C(fg), 2)
    return w


def floor_swatch(zone):
    floor = {"본공장": "바닥/본공장_콘크리트_1", "공용": "바닥/공용", "연구소": "바닥/연구소_청록"}[zone]
    img = Image.new("RGBA", (32, 16), (0, 0, 0, 0))
    img.alpha_composite(SPRITES[floor]["img"], (0, 0))
    for e in ("↙", "↘"):
        img.alpha_composite(SPRITES[f"바닥/안전선_{zone}_{e}"]["img"], (0, 0))
    return img


SCENE_TEXT = {
    "지금": {
        "status": "집필이 SQLD 3장 원고를 쓰는 중 62%",
        "events": [
            ("10:42", "집필", "본공장_주황_글자", "과정 상자를 받아 SQLD 3장 원고를 쓰기 시작"),
            ("10:41", "녹화", "본공장_주황_글자", "SQLD 3장 녹화본을 집필에게 넘김"),
            ("10:38", "기획", "승인_노랑_글자", "대표 창구에 목차안 결재 요청"),
            ("10:30", "접수", "본공장_주황_글자", "새 과정 등록 · SQLD 3장 요약반"),
        ],
    },
    "미래": {
        "status": "집필 62% · 쇼츠기획팀 쇼츠 3편 끝",
        "events": [
            ("10:44", "쇼츠기획", "연구소_청록_글자", "쇼츠 3편 만들기 끝 · 출고로 넘김"),
            ("10:42", "집필", "본공장_주황_글자", "과정 상자를 받아 SQLD 3장 원고를 쓰기 시작"),
            ("10:38", "기획", "승인_노랑_글자", "대표 창구에 목차안 결재 요청"),
            ("10:20", "공장장", "공용_파랑_글자", "3층 두 번째 실(AI조교팀) 문 열림"),
        ],
    },
}


def render_screen(map_img, scene="지금", view_only=False, collapsed=False, note=None, zoom=1, focus=None):
    scr = Image.new("RGBA", (W, H), C("배경"))
    txt = SCENE_TEXT[scene]

    # ---- 위 줄
    _rect(scr, (0, 0, W, 63), C("윗줄"), None, 0)
    _rect(scr, (0, 63, W, 64), C("패널_테두리"), None, 0)
    logo = Image.new("RGBA", (12, 12), (0, 0, 0, 0))
    dl = ImageDraw.Draw(logo)
    dl.rectangle((0, 3, 11, 11), fill=C("본공장_주황"))
    dl.rectangle((2, 0, 4, 3), fill=C("본공장_주황"))
    dl.rectangle((3, 6, 8, 8), fill=C("윗줄"))
    scr.alpha_composite(up(logo), (24, 20))
    draw_text(scr, (58, 20), "강의 공장", "11B", C(T1), 2)
    x = 240
    for k, t in enumerate(["공장", "과정 대장", "볼 곳 목록", "공장 소개"]):
        tw = text_w(t, "11", 2)
        if k == 0:
            _rect(scr, (x - 18, 8, x + tw + 18, 63), C("패널_보조"), None, 0)
            _rect(scr, (x - 18, 58, x + tw + 18, 63), C("본공장_주황"), None, 0)
            draw_text(scr, (x, 20), t, "11", C(T1), 2)
        else:
            draw_text(scr, (x, 20), t, "11", C(T2), 2)
        x += tw + 56
    right_txt = "사내망 · 10:44" if scene == "미래" else "사내망 · 10:42"
    rw = text_w(right_txt, "9", 2)
    draw_text(scr, (W - 24 - rw, 22), right_txt, "9", C(T2), 2)
    if view_only:
        bt = "보기 전용"
        bw = text_w(bt, "11B", 2) + 56
        bx = W - 48 - rw - bw
        _rect(scr, (bx, 14, bx + bw, 50), C("패널_보조"), C("글자_기본"), 2)
        eye = Image.new("RGBA", (9, 6), (0, 0, 0, 0))
        e = ImageDraw.Draw(eye)
        e.ellipse((0, 0, 8, 5), outline=C("글자_기본"))
        e.rectangle((3, 1, 5, 4), fill=C("글자_기본"))
        scr.alpha_composite(up(eye), (bx + 12, 26))
        draw_text(scr, (bx + 40, 20), bt, "11B", C(T1), 2)

    # ---- 공장 지도 패널
    PX0, PY0 = 16, 76
    PX1 = 1848 if collapsed else 1336
    PY1 = 958
    _rect(scr, (PX0, PY0, PX1, PY1), C("지도_바탕"), C("패널_테두리"), 2)
    # 범례(아래)
    ly = PY1 - 46
    _rect(scr, (PX0 + 2, ly - 10, PX1 - 2, PY1 - 2), C("패널"), None, 0)
    _rect(scr, (PX0 + 2, ly - 12, PX1 - 2, ly - 10), C("패널_테두리"), None, 0)
    lx = PX0 + 22
    for label, zone in (("본공장", "본공장"), ("공용", "공용"), ("연구소", "연구소")):
        scr.alpha_composite(floor_swatch(zone), (lx, ly + 2))
        draw_text(scr, (lx + 40, ly + 1), label, "9", C(T1), 2)
        lx += 40 + text_w(label, "9", 2) + 26
    lx += 14
    for label, kind in (("일하는 중", "일반"), ("승인 요청", "승인 요청"), ("실패", "실패"), ("끝", "끝")):
        sw = SPRITES[f"말풍선/{kind}_9칸"]["img"]
        scr.alpha_composite(sw, (lx, ly + 4))
        draw_text(scr, (lx + 20, ly + 1), label, "9", C(T1), 2)
        lx += 20 + text_w(label, "9", 2) + 22
    hint = "모자 색 = 소속 · 새 실은 마지막 실 다음 자리에, 고리가 차면 바깥 층으로"
    if not collapsed:
        hint = "모자 색 = 소속"
    draw_text(scr, (PX1 - 22 - text_w(hint, "9", 2), ly + 1), hint, "9", C(T2), 2)

    # 지도 그림(1배는 통째로 가운데, 2배는 focus 를 가운데 두고 잘라 보이기 + 작은 전체 지도)
    area_top, area_bot = PY0 + 56, ly - 14
    if zoom == 1:
        mx = PX0 + (PX1 - PX0 - map_img.width) // 2
        my = area_top + max(0, (area_bot - area_top - map_img.height) // 2)
        scr.alpha_composite(map_img, (mx, my))
    else:
        vx0, vy0, vx1, vy1 = PX0 + 2, PY0 + 2, PX1 - 2, ly - 12
        vw, vh = vx1 - vx0, vy1 - vy0
        fx, fy = focus
        cw, ch = vw // zoom, vh // zoom
        cx0 = int(max(0, min(map_img.width - cw, fx - cw / 2)))
        cy0 = int(max(0, min(map_img.height - ch, fy - ch / 2 - 40)))
        part = up(map_img.crop((cx0, cy0, cx0 + cw, cy0 + ch)), zoom)
        scr.alpha_composite(part, (vx0, vy0))
        # 작은 전체 지도(오른쪽 아래)
        k = 4
        mini = map_img.resize((map_img.width // k, map_img.height // k), Image.BOX)
        mw, mh = mini.size
        bx1, by1 = PX1 - 16, ly - 26
        bx0, by0 = bx1 - mw - 16, by1 - mh - 40
        _rect(scr, (bx0, by0, bx1, by1), C("패널"), C("패널_테두리"), 2)
        draw_text(scr, (bx0 + 10, by0 + 6), "전체 지도", "9", C(T2), 2)
        bg = Image.new("RGBA", mini.size, C("지도_바탕"))
        bg.alpha_composite(mini)
        scr.alpha_composite(bg, (bx0 + 8, by0 + 32))
        ImageDraw.Draw(scr).rectangle((bx0 + 8 + cx0 // k, by0 + 32 + cy0 // k, bx0 + 8 + (cx0 + cw) // k,
                                       by0 + 32 + (cy0 + ch) // k), outline=C("본공장_주황"), width=2)
    # 지도 위 왼쪽: 지금 상황(접었을 때) / 장면 표시
    cx = PX0 + 16
    if collapsed:
        w = _chip(scr, cx, PY0 + 14, "지금", "본공장_주황", TB)
        st = txt["status"]
        sw_ = text_w(st, "9", 2) + 24
        _rect(scr, (cx + w, PY0 + 14, cx + w + sw_, PY0 + 48), C("패널"), C("패널_테두리"), 2)
        draw_text(scr, (cx + w + 12, PY0 + 19), st, "9", C(T1), 2)
        cx += w + sw_ + 12
    if note:
        _chip(scr, cx, PY0 + 14, note, "연구소_청록_밝음", TB)
    # 지도 위 오른쪽: 층 수와 배율
    rings = "1층 · 2층 · 3층" if scene == "미래" else "1층 · 2층 일부"
    zt = f"{rings}   {zoom}배"
    zw = text_w(zt, "9", 2) + 24
    _rect(scr, (PX1 - 16 - zw, PY0 + 14, PX1 - 16, PY0 + 48), C("패널"), C("패널_테두리"), 2)
    draw_text(scr, (PX1 - 4 - zw, PY0 + 19), zt, "9", C(T2), 2)

    # ---- 아래 사건 기록
    LY0 = 968
    _rect(scr, (PX0, LY0, PX1, H - 12), C("패널"), C("패널_테두리"), 2)
    draw_text(scr, (PX0 + 20, LY0 + 12), "사건 기록", "11B", C(T1), 2)
    for k, (tm, who, col, msg) in enumerate(txt["events"]):
        yy = LY0 + 8 + k * 23
        draw_text(scr, (PX0 + 190, yy), tm, "9", C(T2), 2)
        draw_text(scr, (PX0 + 270, yy), who, "9", C(col), 2)
        draw_text(scr, (PX0 + 390, yy), msg, "9", C(T1), 2)

    if collapsed:
        _rail(scr, view_only)
    else:
        _chat(scr, txt, view_only)
    return scr


def _rail(scr, view_only):
    RX0, RX1 = 1856, 1904
    _rect(scr, (RX0, 76, RX1, H - 12), C("패널"), C("패널_테두리"), 2)
    # 펼치기 단추
    _rect(scr, (RX0 + 6, 86, RX1 - 6, 122), C("패널_보조"), C("패널_테두리"), 2)
    _tri(scr, RX0 + 19, 96, 8, "left", C(T1))
    y = 140
    for ch in "대화":
        cw = text_w(ch, "11B", 2)
        draw_text(scr, (RX0 + (RX1 - RX0 - cw) // 2, y), ch, "11B", C(T1), 2)
        y += 28
    if not view_only:
        # 결재 대기 표시
        _rect(scr, (RX0 + 8, y + 10, RX1 - 8, y + 42), C("승인_노랑"), C("외곽선"), 2)
        t = "1"
        draw_text(scr, (RX0 + (RX1 - RX0 - text_w(t, "11B", 2)) // 2, y + 13), t, "11B", C(TB), 2)
        y += 52
        for ch in "결재":
            cw = text_w(ch, "9", 2)
            draw_text(scr, (RX0 + (RX1 - RX0 - cw) // 2, y), ch, "9", C("승인_노랑_글자"), 2)
            y += 22
    head = SPRITES["직원/공장장/↙/서기"]["img"].crop((2, 1, 14, 13))
    scr.alpha_composite(up(head, 2), (RX0 + 12, H - 12 - 44))


def _chat(scr, txt, view_only):
    RX0, RX1 = 1344, 1904
    _rect(scr, (RX0, 76, RX1, 136), C("패널"), C("패널_테두리"), 2)
    w = _chip(scr, RX0 + 14, 89, "지금", "본공장_주황", TB)
    draw_text(scr, (RX0 + 28 + w, 95), txt["status"], "9", C(T1), 2)

    CY0 = 148
    _rect(scr, (RX0, CY0, RX1, H - 12), C("패널"), C("패널_테두리"), 2)
    head = SPRITES["직원/공장장/↙/서기"]["img"].crop((2, 1, 14, 13))
    _rect(scr, (RX0 + 16, CY0 + 14, RX0 + 56, CY0 + 54), C("패널_보조"), None, 0)
    scr.alpha_composite(up(head, 3).crop((0, 0, 36, 36)), (RX0 + 18, CY0 + 16))
    draw_text(scr, (RX0 + 70, CY0 + 14), "공장장과 대화", "11B", C(T1), 2)
    draw_text(scr, (RX0 + 70, CY0 + 42), "결재 대기 1건", "9", C("승인_노랑_글자"), 2)
    # 접기 단추
    bt = "접기"
    bw = text_w(bt, "9", 2) + 46
    bx = RX1 - 16 - bw
    _rect(scr, (bx, CY0 + 18, RX1 - 16, CY0 + 52), C("패널_보조"), C("패널_테두리"), 2)
    draw_text(scr, (bx + 12, CY0 + 23), bt, "9", C(T1), 2)
    _tri(scr, RX1 - 36, CY0 + 27, 8, "right", C(T1))
    _rect(scr, (RX0 + 2, CY0 + 72, RX1 - 2, CY0 + 74), C("패널_테두리"), None, 0)

    y = CY0 + 92
    maxw = 400

    def msg(text, mine, time):
        nonlocal y
        lines = _wrap(text, "11", 2, maxw)
        bw = max(text_w(s, "11", 2) for s in lines) + 32
        bh = len(lines) * 30 + 20
        if mine:
            x0 = RX1 - 20 - bw
            _rect(scr, (x0, y, x0 + bw, y + bh), C("사용자_말풍선"), None, 0)
        else:
            x0 = RX0 + 20
            _rect(scr, (x0, y, x0 + bw, y + bh), C("패널_보조"), C("패널_테두리"), 2)
        for k, s in enumerate(lines):
            draw_text(scr, (x0 + 16, y + 10 + k * 30), s, "11", C(T1), 2)
        tw = text_w(time, "9", 2)
        draw_text(scr, ((x0 + bw - tw) if mine else x0, y + bh + 4), time, "9", C(T2), 2)
        y += bh + 36

    msg("SQLD 3장 요약반을 만들어 주세요.", True, "10:29")
    msg("접수했어요. 기획 → 녹화 → 집필 → 요약 순서로 진행할게요.", False, "공장장 · 10:30")
    x0, x1 = RX0 + 20, RX1 - 20
    ch = 176 if not view_only else 150
    _rect(scr, (x0, y, x1, y + ch), C("패널"), C("승인_노랑"), 3)
    _rect(scr, (x0 + 3, y + 3, x1 - 3, y + 8), C("승인_바탕"), None, 0)
    scr.alpha_composite(up(SPRITES["아이콘/상태_승인"]["img"], 3), (x0 + 16, y + 16))
    draw_text(scr, (x0 + 56, y + 16), "승인 요청 · 기획", "11B", C("승인_노랑_글자"), 2)
    draw_text(scr, (x0 + 18, y + 54), "SQLD 3장 목차안 (12개 절)", "11", C(T1), 2)
    draw_text(scr, (x0 + 18, y + 84), "대표 창구 앞에서 기다리는 중", "9", C(T2), 2)
    if not view_only:
        bx = x0 + 18
        _rect(scr, (bx, y + 118, bx + 120, y + 160), C("승인_노랑"), C("외곽선"), 2)
        draw_text(scr, (bx + 36, y + 127), "승인", "11B", C(TB), 2)
        _rect(scr, (bx + 136, y + 118, bx + 256, y + 160), C("패널"), C("글자_보조"), 2)
        draw_text(scr, (bx + 172, y + 127), "반려", "11B", C(T1), 2)
    else:
        draw_text(scr, (x0 + 18, y + 112), "결재는 대표 창구 화면에서만 할 수 있어요", "9", C(T2), 2)
    y += ch + 24
    msg("녹화본이 넘어와서 지금은 집필이 원고를 쓰고 있어요. 62%예요.", False, "공장장 · 10:42")

    IY0 = H - 12 - 84
    _rect(scr, (RX0 + 2, IY0 - 2, RX1 - 2, IY0), C("패널_테두리"), None, 0)
    if not view_only:
        _rect(scr, (RX0 + 16, IY0 + 16, RX1 - 132, IY0 + 68), C("입력칸"), C("패널_테두리"), 2)
        draw_text(scr, (RX0 + 32, IY0 + 30), "공장장에게 말하기…", "11", C(T2), 2)
        _rect(scr, (RX1 - 120, IY0 + 16, RX1 - 16, IY0 + 68), C("본공장_주황"), None, 0)
        draw_text(scr, (RX1 - 104, IY0 + 30), "보내기", "11B", C(TB), 2)
    else:
        t = "보기 전용 화면이라 말을 걸 수 없어요"
        draw_text(scr, (RX0 + (RX1 - RX0 - text_w(t, "9", 2)) // 2, IY0 + 32), t, "9", C(T2), 2)


# 화면 틀에서 쓰는 글자/바탕 짝(대비 검사용)
UI_TEXT_PAIRS = [
    ("글자_기본", "배경", "화면 바탕 글자"), ("글자_기본", "윗줄", "탭 글자"), ("글자_보조", "윗줄", "비활성 탭·시계"),
    ("글자_기본", "패널_보조", "선택된 탭·공장장 말"), ("글자_기본", "패널", "패널 글자"),
    ("글자_보조", "패널", "보조 글자·시간"), ("글자_보조", "패널_보조", "카드 보조 글자"),
    ("글자_기본", "지도_바탕", "지도 위 글자"), ("글자_보조", "지도_바탕", "지도 위 보조 글자"),
    ("글자_기본", "사용자_말풍선", "사용자 말"), ("글자_보조", "입력칸", "입력칸 안내 글자"),
    ("글자_어두움", "승인_노랑", "승인 버튼·결재 수"), ("글자_어두움", "본공장_주황", "보내기 버튼·지금 칩·정문"),
    ("본공장_주황_글자", "패널", "사건 기록 본공장"), ("승인_노랑_글자", "패널", "결재 대기 글자·승인 카드 제목"),
    ("공용_파랑_글자", "패널", "사건 기록 공용"), ("연구소_청록_글자", "패널", "사건 기록 연구소"),
    ("끝_초록_글자", "패널", "끝 강조 글자"), ("실패_빨강_글자", "패널", "실패 강조 글자"),
    ("글자_어두움", "연구소_청록_밝음", "연구소 묶음 이름표·장면 표시"),
    ("글자_어두움", "본공장_주황_밝음", "본공장 묶음 이름표"),
    ("문패_글자", "문패_판", "문패"), ("문패_글자", "#FFF1E2", "일하는 실 문패"),
    ("글자", "일반_바탕", "말풍선 일반"), ("글자", "승인_바탕", "말풍선 승인 요청"),
    ("글자", "실패_바탕", "말풍선 실패"), ("글자", "끝_바탕", "말풍선 끝"),
    ("글자_어두움", "#CDBDF6", "배지 연구"), ("글자_어두움", "#FFD58A", "배지 시범"), ("글자_어두움", "#9EE6B8", "배지 양산"),
    ("글자_어두움", "종이", "선반표"),
]
