"""가운데 마당 + 바깥으로 감겨 나가는 나선형 고리 배치.

규칙
- 실은 모두 바닥 6×5칸(고리를 따라 6, 깊이 5). 왼·오른 변에서는 5×6으로 눕는다.
- 1층 고리는 마당(24×18)을 둘러싼다. 층 사이에는 복도 1칸.
- 각 층은 아래 변의 정문 통로 칸(x 12~18)에서 시작해 시계 방향으로 채운다.
  (화면 기준 시계 방향: 아래 변 → 왼 변 → 위 변 → 오른 변 → 아래 변 나머지)
- 층이 차면 다음 층 첫 칸으로 넘어간다(나선). 모서리 5×5는 통로(실 없음).
- 문은 언제나 안쪽(마당 쪽)을 본다.
"""
from PIL import Image, ImageDraw

from fx_core import C, Iso, text_w, draw_text, FONT_PX
import fx_art
from fx_art import SPRITES, sign_img, bubble_img, nine_render

ALONG, DEPTH = 6, 5
CORRIDOR = 1
YARD_W, YARD_H = 24, 18
GATE_X = 12
STEP = DEPTH + CORRIDOR

FLOOR = {"본공장": ("바닥/본공장_콘크리트_1", "바닥/본공장_콘크리트_2"), "공용": ("바닥/공용", "바닥/공용"),
         "연구소": ("바닥/연구소_청록", "바닥/연구소_청록")}
DOOR_EDGE = {"bottom": "↗", "top": "↙", "left": "↘", "right": "↖"}


# ------------------------------------------------------------------ 자리 계산
def ring_inner(k):
    e = STEP * (k - 1)
    return (-e, -e, YARD_W + e, YARD_H + e)


def ring_sequence(k):
    """k층의 칸 순서(정문 다음부터 시계 방향). 모서리 표시 ('corner', rect) 포함."""
    x0, y0, x1, y1 = ring_inner(k)
    A, D = ALONG, DEPTH
    seq = []
    for x in sorted([x for x in range(x0, x1, A) if x < GATE_X], reverse=True):
        seq.append(("bottom", (x, y1, A, D)))
    seq.append(("corner", (x0 - D, y1, D, D)))
    for y in sorted(range(y0, y1, A), reverse=True):
        seq.append(("left", (x0 - D, y, D, A)))
    seq.append(("corner", (x0 - D, y0 - D, D, D)))
    for x in range(x0, x1, A):
        seq.append(("top", (x, y0 - D, A, D)))
    seq.append(("corner", (x1, y0 - D, D, D)))
    for y in range(y0, y1, A):
        seq.append(("right", (x1, y, D, A)))
    seq.append(("corner", (x1, y1, D, D)))
    for x in sorted([x for x in range(x0, x1, A) if x > GATE_X], reverse=True):
        seq.append(("bottom", (x, y1, A, D)))
    gate = (GATE_X, y1, A, D)
    return seq, gate


def ring_capacity(k):
    return sum(1 for s in ring_sequence(k)[0] if s[0] != "corner")


def door_tiles(band, r):
    rx, ry, rw, rh = r
    if band == "bottom":
        return [(rx + 4, ry), (rx + 5, ry)]
    if band == "top":
        return [(rx + 2, ry + rh - 1), (rx + 3, ry + rh - 1)]
    if band == "left":
        return [(rx + rw - 1, ry + 2), (rx + rw - 1, ry + 3)]
    return [(rx, ry + 2), (rx, ry + 3)]


def door_point(band, r):
    rx, ry, rw, rh = r
    return {"bottom": (rx + 5, ry, 26), "top": (rx + 3, ry + rh, 16),
            "left": (rx + rw, ry + 3, 16), "right": (rx, ry + 3, 26)}[band]


# ------------------------------------------------------------------ 장면 정의
def R(name, zone, kind=None, badge=None, group=None):
    return {"name": name, "zone": zone, "kind": kind or name, "badge": badge, "group": group}


EMPTY = {"name": "빈 실(공사 예정)", "zone": None, "kind": "빈 실", "badge": None, "group": None}

RING1 = [
    R("안내 데스크", "공용", "안내"), R("접수", "본공장"), R("창고", "공용"), R("기획", "본공장"),
    R("녹화", "본공장"), R("집필", "본공장"), R("요약", "본공장"), R("아나운서실", "공용"),
    R("편집", "본공장"), R("책방", "본공장"), R("QA", "본공장"), R("출고", "본공장"),
    R("대표 창구", "공용", "창구"),
]
MKT = "연구소 · 마케팅실"
SUB = "본공장 부라인"

CURRENT = {
    1: RING1,
    2: [R("쇼츠기획팀", "연구소", "연구팀", "시범", MKT), R("게임기획팀", "연구소", "연구팀", "연구", MKT),
        R("새 팀", "연구소", "공사팀", None, MKT), EMPTY],
}

_sub = [R(f"부라인 {n}", "본공장", n, None, SUB) for n in
        ("접수", "기획", "녹화", "집필", "요약", "편집", "책방", "QA", "출고")]
_labs = [R(n, "연구소", "연구팀", b) for n, b in
         (("번역팀", "시범"), ("퀴즈팀", "연구"), ("튜터팀", "양산"), ("해설팀", "연구"), ("음성팀", "시범"),
          ("데이터팀", "연구"), ("실험팀", "연구"), ("앱기획팀", "연구"), ("평가팀", "시범"))]
FUTURE = {
    1: RING1,
    2: [R("쇼츠기획팀", "연구소", "연구팀", "양산", MKT), R("게임기획팀", "연구소", "연구팀", "시범", MKT),
        R("웹툰기획팀", "연구소", "연구팀", "연구", MKT)] + _sub + _labs,
    3: [R("VR팀", "연구소", "연구팀", "연구"), R("AI조교팀", "연구소", "연구팀", "연구"), EMPTY, EMPTY, EMPTY, EMPTY],
}

STAFF_IDLE_SPOTS = [(4.5, 5.6, "↗"), (6.3, 5.5, "↖"), (16.5, 5.6, "↗"), (18.2, 5.3, "↙"), (4.4, 13.6, "↗"),
                    (6.4, 13.4, "↖"), (16.6, 13.6, "↗"), (18.3, 13.2, "↙"), (9.5, 9.0, "↘"), (11.0, 9.7, "↙"),
                    (13.3, 8.8, "↖"), (8.6, 11.3, "↗"), (14.5, 11.0, "↘")]
YARD_PROPS = [("집기/벤치", 4, 4), ("집기/벤치", 16, 4), ("집기/벤치", 4, 12), ("집기/벤치", 16, 12),
              ("집기/자판기", 10.6, 1.4), ("집기/자판기", 11.7, 1.4), ("집기/휴지통", 13.0, 1.6),
              ("집기/화분", 1.4, 1.4), ("집기/화분", 21.6, 1.4), ("집기/화분", 1.4, 15.6), ("집기/화분", 21.6, 15.6),
              ("집기/화분", 11.0, 6.6), ("집기/화분", 12.0, 11.4)]

SCENES = {
    "지금": {
        "rings": CURRENT,
        "working": {"집필": ("집필", "일반", ["SQLD 3장 원고", "집필 중"], 0.62)},
        "queue": {"기획": ("승인 요청", ["SQLD 3장 목차안", "결재 부탁드려요"])},
        "idle": ["접수", "녹화", "요약", "편집", "책방", "QA", "출고", "아나운서", "발음 담당", "창고지기", "안내",
                 "쇼츠기획", "게임기획"],
    },
    "미래": {
        "rings": FUTURE,
        "working": {"집필": ("집필", "일반", ["SQLD 3장 원고", "집필 중"], 0.62),
                    "쇼츠기획": ("쇼츠기획팀", "끝", ["쇼츠 3편", "출고 끝"], 1.0)},
        "queue": {"기획": ("승인 요청", ["SQLD 3장 목차안", "결재 부탁드려요"])},
        "idle": ["접수", "녹화", "요약", "편집", "책방", "QA", "출고", "아나운서", "발음 담당", "창고지기", "안내",
                 "게임기획"],
    },
}


# ------------------------------------------------------------------ 배치 만들기
def build_layout(rings):
    rooms, corners, gates, corridors = [], [], [], []
    maxk = max(rings)
    for k in sorted(rings):
        entries = rings[k]
        seq, gate = ring_sequence(k)
        cap = sum(1 for s in seq if s[0] != "corner")
        assert len(entries) <= cap, f"{k}층 칸 {cap}개를 넘음"
        gates.append({"ring": k, "rect": gate})
        if k < maxk:
            corridors.append(k)
        j = 0
        pending = None
        for band, rect in seq:
            if band == "corner":
                pending = rect
                continue
            if j >= len(entries):
                break
            if pending:
                corners.append(pending)
                pending = None
            e = dict(entries[j])
            e.update({"ring": k, "index": j + 1, "band": band, "rect": rect, "door_edge": DOOR_EDGE[band],
                      "door_tiles": door_tiles(band, rect), "sign_at": door_point(band, rect)})
            rooms.append(e)
            j += 1
    return {"rooms": rooms, "corners": corners, "gates": gates, "corridors": corridors}


def corridor_tiles(k):
    x0, y0, x1, y1 = ring_inner(k)
    ox0, oy0, ox1, oy1 = x0 - DEPTH, y0 - DEPTH, x1 + DEPTH, y1 + DEPTH
    out = []
    for x in range(ox0 - 1, ox1 + 1):
        for y in range(oy0 - 1, oy1 + 1):
            if not (ox0 <= x < ox1 and oy0 <= y < oy1):
                out.append((x, y))
    return out


def conveyor_tiles(layout):
    """1층 고리 안쪽(마당 가장자리) 컨베이어. 문 앞·정문 앞은 비운다."""
    gaps = set()
    for r in layout["rooms"]:
        if r["ring"] != 1:
            continue
        for (tx, ty) in r["door_tiles"]:
            gaps.add({"bottom": (tx, YARD_H - 1), "top": (tx, 0), "left": (0, ty), "right": (YARD_W - 1, ty)}[r["band"]])
    for x in range(GATE_X + 1, GATE_X + ALONG - 1):
        gaps.add((x, YARD_H - 1))
    tiles = []
    for x in range(0, YARD_W):
        tiles.append((x, 0, "↘"))
    for y in range(1, YARD_H):
        tiles.append((YARD_W - 1, y, "↙"))
    for x in range(YARD_W - 2, -1, -1):
        tiles.append((x, YARD_H - 1, "↖"))
    for y in range(YARD_H - 2, 0, -1):
        tiles.append((0, y, "↗"))
    return [(x, y, d) for (x, y, d) in tiles if (x, y) not in gaps]


# ------------------------------------------------------------------ 실 안 집기
def room_items(r):
    """(스프라이트, x, y, z) 목록과 일하는 자리(x, y, 방향)."""
    rx, ry, rw, rh = r["rect"]
    band, kind = r["band"], r["kind"]
    items = []
    if band == "bottom":
        bench = (rx + 1.1, ry + 0.25)
    elif band == "top":
        bench = (rx + 2.0, ry + 0.2)
    else:
        bench = (rx + 1.5, ry + 0.2)
    spot = (bench[0] + 1.0, bench[1] + 1.55, "↗")
    PA = (rx + 0.15, ry + 0.15)
    PB = (rx + rw - 1.1, ry + rh - 1.15) if band == "bottom" else (rx + rw - 1.1, ry + 0.15)
    PC = (rx + 0.15, ry + rh - 1.15)

    def put(name, p, z=0):
        items.append((name, p[0], p[1], z))

    main_bench = {"접수": "작업대_접수", "기획": "작업대_기획", "녹화": "작업대_녹화", "집필": "작업대_집필",
                  "편집": "작업대_편집", "책방": "작업대_책방", "QA": "작업대_QA", "출고": "작업대_출고"}
    extras = {"접수": [("서류선반", PA), ("화분", PC)], "기획": [("화이트보드", PA), ("화분", PC)],
              "녹화": [("카메라_삼각대", PA), ("조명", PB)], "집필": [("서류선반", PA), ("화분", PB)],
              "편집": [("서류선반", PA), ("화분", PB)], "책방": [("책장", PA), ("책장", PB)],
              "QA": [("화이트보드", PA), ("서류선반", PB)], "출고": [("팔레트_상자", PA), ("팔레트_상자", PC)]}
    if kind in main_bench:
        put("집기/" + main_bench[kind], bench)
        for n, p in extras[kind]:
            put("집기/" + n, p)
    elif kind == "요약":
        put("집기/작업대_요약", (rx + 0.2, ry + 1.2))
        put("집기/서류선반", PB)
        put("집기/화분", PC)
        spot = (rx + 1.8, ry + 2.2, "↖")
    elif kind == "창고":
        put("집기/완성품선반_SQLD", (rx + 0.3, ry + 0.15))
        put("집기/완성품선반_컴활", (rx + 2.6, ry + 0.15))
        put("집기/완성품선반_정처", (rx + 0.3, ry + 2.6))
        spot = (rx + 3.0, ry + 1.9, "↖")
    elif kind == "아나운서실":
        items.append(("집기/녹음부스_뒤", rx + 0.3, ry + 0.3, 0))
        items.append(("집기/녹음부스_앞", rx + 0.3, ry + 0.3, 0))
        put("집기/발음사전_책상", (rx + 3.2, ry + 0.2))
        put("집기/목소리_의뢰함", (rx + 5.0, ry + 1.2))
        spot = (rx + 0.75, ry + 1.7, "↗")
    elif kind == "안내":
        put("집기/안내데스크", (rx + 1.0, ry + 1.2))
        put("집기/화분", PA)
        put("집기/서류선반", PC)
        spot = (rx + 2.0, ry + 2.8, "↗")
    elif kind == "창구":
        put("집기/대표창구", (rx + 0.6, ry + 1.4))
        put("집기/화분", PA)
        spot = (rx + 2.5, ry + 2.5, "↖")
    elif kind == "연구팀":
        put("집기/작업대", bench)
        if r["badge"] == "연구":
            put("집기/화이트보드", PA)
            put("집기/견본상자", (bench[0] + 1.3, bench[1] + 0.25), 12)
        elif r["badge"] == "시범":
            put("집기/선반_한칸", PB)
            put("집기/화분", PC)
        elif r["badge"] == "양산":
            put("집기/컨베이어_소형", (rx + 0.4, ry + rh - 1.6) if band != "left" else (rx + 0.3, ry + rh - 1.5))
            put("집기/선반_한칸", PB)
    elif kind == "공사팀":
        put("집기/작업대", bench)
        put("집기/공사예정_표지", (rx + rw / 2 - 0.5, ry + rh / 2 - 0.2))
        put("집기/고깔", (rx + 0.6, ry + rh - 1.1))
        put("집기/고깔", (rx + rw - 1.4, ry + rh - 1.1))
    return items, spot


def room_queue_tiles(r):
    rx, ry, rw, rh = r["rect"]
    if r["kind"] == "창구":
        return "바닥/줄자리_결재", [(rx + 2, ry + 2), (rx + 3, ry + 2), (rx + 4, ry + 2), (rx + 5, ry + 2)]
    if r["kind"] == "아나운서실":
        return "바닥/줄자리_목소리", [(rx + 5, ry + 2), (rx + 5, ry + 3), (rx + 4, ry + 3)]
    return None, []


# ------------------------------------------------------------------ 그리기 도우미
def place(canvas, iso, name, x, y, z=0):
    s = SPRITES[name]
    X, Y = iso.pt(x, y, z)
    ax, ay = s["anchor"] or (0, 0)
    canvas.alpha_composite(s["img"], (int(round(X - ax)), int(round(Y - ay))))


def paste_center(canvas, img, X, Y):
    canvas.alpha_composite(img, (int(round(X - img.width / 2)), int(round(Y - img.height / 2))))


def chip(label, bg, fg, kind="11B"):
    w = text_w(label, kind) + 10
    h = FONT_PX[kind] + 5
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=2, fill=C("외곽선"))
    d.rectangle((1, 1, w - 2, h - 2), fill=C(bg))
    draw_text(img, (5, 2), label, kind, C(fg))
    return img


def _overlap(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0


# ------------------------------------------------------------------ 지도 그리기
def render_map(scene_name):
    sc = SCENES[scene_name]
    L = build_layout(sc["rings"])
    rooms = L["rooms"]
    # 그릴 바닥 칸 모으기
    floor = {}
    for x in range(YARD_W):
        for y in range(YARD_H):
            floor[(x, y)] = "바닥/대기마당_나무"
    for k in L["corridors"]:
        for t in corridor_tiles(k):
            floor[t] = "바닥/통로_콘크리트"
    for g in L["gates"]:
        gx, gy, gw, gh = g["rect"]
        for x in range(gx, gx + gw):
            for y in range(gy, gy + gh):
                arrow = x in (gx + 2, gx + 3)
                floor[(x, y)] = "바닥/통로_화살표_↗" if arrow else "바닥/통로_콘크리트"
    for (cx, cy, cw, ch) in L["corners"]:
        for x in range(cx, cx + cw):
            for y in range(cy, cy + ch):
                floor[(x, y)] = "바닥/통로_콘크리트"
    for r in rooms:
        rx, ry, rw, rh = r["rect"]
        for x in range(rx, rx + rw):
            for y in range(ry, ry + rh):
                if r["zone"]:
                    a, b = FLOOR[r["zone"]]
                    floor[(x, y)] = a if (x * 7 + y * 3) % 5 else b
                else:
                    floor.pop((x, y), None)
    xs = [x for x, _ in floor] + [r["rect"][0] for r in rooms] + [r["rect"][0] + r["rect"][2] for r in rooms]
    ys = [y for _, y in floor] + [r["rect"][1] for r in rooms] + [r["rect"][1] + r["rect"][3] for r in rooms]
    xa, xb, ya, yb = min(xs), max(xs) + 1, min(ys), max(ys) + 1
    pad, top = 24, 70
    W = int((xb - ya - (xa - yb)) * 16 + pad * 2)
    H = int((xb + yb - xa - ya) * 8 + top + pad)
    iso = Iso(int(-(xa - yb) * 16 + pad), int(-(xa + ya) * 8 + top))
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    # 1) 바닥
    for (x, y), name in floor.items():
        place(canvas, iso, name, x, y)
    # 2) 실 바닥 위: 구역 선, 문 매트, 줄 자리
    for r in rooms:
        if not r["zone"]:
            continue
        rx, ry, rw, rh = r["rect"]
        doors = set(r["door_tiles"])
        z = r["zone"]
        for x in range(rx, rx + rw):
            for y in range(ry, ry + rh):
                if (x, y) in doors:
                    place(canvas, iso, f"바닥/문앞_{z}", x, y)
                    continue
                if y == ry:
                    place(canvas, iso, f"바닥/안전선_{z}_↗", x, y)
                if y == ry + rh - 1:
                    place(canvas, iso, f"바닥/안전선_{z}_↙", x, y)
                if x == rx:
                    place(canvas, iso, f"바닥/안전선_{z}_↖", x, y)
                if x == rx + rw - 1:
                    place(canvas, iso, f"바닥/안전선_{z}_↘", x, y)
        qn, qt = room_queue_tiles(r)
        for (x, y) in qt:
            place(canvas, iso, qn, x, y)

    # 3) 깊이 정렬해서 세우기
    items = []
    wall_edges = set()
    for r in rooms:
        if not r["zone"]:
            continue
        rx, ry, rw, rh = r["rect"]
        for x in range(rx, rx + rw):
            wall_edges.add(("h", x, ry))
        for y in range(ry, ry + rh):
            wall_edges.add(("v", rx, y))
    for r in rooms:
        rx, ry, rw, rh = r["rect"]
        if not r["zone"]:
            tag = "가로" if rw == 6 else "세로"
            items.append((rx + ry + 0.2, f"실/빈실_공사예정_{tag}", rx, ry, 0))
            continue
        z = r["zone"]
        doors = set(r["door_tiles"])
        de = r["door_edge"]
        for x in range(rx, rx + rw):
            if not (de == "↗" and (x, ry) in doors):
                items.append((x + ry + 0.5 - 0.01, f"벽/반벽_{z}_↗", x, ry, 0))
            yb_ = ry + rh
            if ("h", x, yb_) not in wall_edges and not (de == "↙" and (x, yb_ - 1) in doors):
                items.append((x + yb_ + 0.5, f"벽/턱_{z}_↙", x, yb_ - 1, 0))
        for y in range(ry, ry + rh):
            if not (de == "↖" and (rx, y) in doors):
                items.append((rx + y + 0.5 - 0.01, f"벽/반벽_{z}_↖", rx, y, 0))
            xb_ = rx + rw
            if ("v", xb_, y) not in wall_edges and not (de == "↘" and (xb_ - 1, y) in doors):
                items.append((xb_ + y + 0.5, f"벽/턱_{z}_↘", xb_ - 1, y, 0))
        its, spot = room_items(r)
        r["work_spot"] = spot
        for (name, x, y, zz) in its:
            fw, fh = SPRITES[name].get("footprint", [1, 1])
            if name.endswith("녹음부스_뒤"):
                key = x + y + 0.5
            elif name.endswith("녹음부스_앞"):
                key = x + y + 2.6
            else:
                key = x + fw / 2 + y + fh / 2 + (0.05 if zz else 0)
            items.append((key, name, x, y, zz))
    for (x, y, d) in conveyor_tiles(L):
        items.append((x + y + 0.9, f"집기/컨베이어_{d}_1", x, y, 0))
    items.append((4 + 0 + 1.05, "집기/과정상자", 4.0, 0.25, 6))
    for (name, x, y) in YARD_PROPS:
        fw, fh = SPRITES[name].get("footprint", [1, 1])
        items.append((x + fw / 2 + y + fh / 2, name, x, y, 0))
    for (cx, cy, cw, ch) in L["corners"]:
        items.append((cx + cy + 5, "집기/화분", cx + 2.0, cy + 2.0, 0))

    # 직원
    by_name = {r["name"]: r for r in rooms}
    chars = []
    for who, (room, kind, lines, prog) in sc["working"].items():
        r = by_name[room]
        x, y, d = r["work_spot"]
        chars.append((who, x, y, d, "일하기1", True, (kind, lines, prog)))
    for who, (kind, lines) in sc["queue"].items():
        r = by_name["대표 창구"]
        rx, ry = r["rect"][:2]
        chars.append((who, rx + 2.5, ry + 2.5, "↖", "서기", False, (kind, lines, None)))
    rr = by_name["대표 창구"]
    chars.append(("공장장", rr["rect"][0] + 1.25, rr["rect"][1] + 4.1, "↗", "서기", False, None))
    for who, (x, y, d) in zip(sc["idle"], STAFF_IDLE_SPOTS):
        fr = "걷기2" if who == "책방" else "서기"
        chars.append((who, x, y, d, fr, False, None))
    for (who, x, y, d, fr, hl, _) in chars:
        items.append((x + y, ("char", hl), f"직원/{who}/{d}/{fr}", x, y))

    items.sort(key=lambda t: t[0])
    for it in items:
        if isinstance(it[1], tuple):
            _, (_, hl), name, x, y = it
            place(canvas, iso, "집기/발밑_강조" if hl else "집기/그림자", x, y)
            place(canvas, iso, name, x, y)
        else:
            _, name, x, y, z = it
            place(canvas, iso, name, x, y, z)

    # 4) 문패 층(실마다 하나)
    signs = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sign_rects = []
    active_rooms = {room for (room, *_rest) in sc["working"].values()}
    # 창고 선반 표
    if "창고" in by_name:
        rx, ry = by_name["창고"]["rect"][:2]
        for label, (sx, sy) in (("SQLD", (rx + 1.3, ry + 0.7)), ("컴활", (rx + 3.6, ry + 0.7)),
                                ("정처", (rx + 1.3, ry + 3.15))):
            w = text_w(label, "7") + 6
            plate = nine_render(SPRITES["문패/선반표"]["img"], w, 11, (3, 3, 3, 3))
            draw_text(plate, (3, 1), label, "7", C("글자_어두움"))
            X, Y = iso.pt(sx, sy, 30)
            paste_center(signs, plate, X, Y)
            sign_rects.append((X - w / 2, Y - 6, X + w / 2, Y + 6))
    for r in rooms:
        x, y, z = r["sign_at"]
        X, Y = iso.pt(x, y, z)
        if r["zone"]:
            img = sign_img(r["name"], r["zone"], r["badge"], kind="11", active=r["name"] in active_rooms)
        else:
            img = sign_img("빈 실(공사 예정)", "본공장", None, kind="11")
            img = _grey_sign(img)
            X, Y = iso.pt(r["rect"][0] + r["rect"][2] / 2, r["rect"][1] + r["rect"][3] / 2, 34)
        best = None
        for k, dz in enumerate((0, 10, -8, 20, -16, 30)):
            box = (X - img.width / 2, Y - dz - img.height / 2, X + img.width / 2, Y - dz + img.height / 2)
            cost = sum(_overlap(box, q) for q in sign_rects) * 10 + k
            if best is None or cost < best[0]:
                best = (cost, Y - dz, box)
        _, Y, box = best
        r["sign_px"] = (X, Y)
        sign_rects.append(box)
        paste_center(signs, img, X, Y)
    # 층 표시·정문·묶음 이름표
    for g in L["gates"]:
        gx, gy, gw, gh = g["rect"]
        X, Y = iso.pt(gx + gw / 2, gy + gh / 2, 0)
        c = chip(f"{g['ring']}층", "패널", "글자_기본")
        paste_center(signs, c, X, Y)
        sign_rects.append((X - c.width / 2, Y - c.height / 2, X + c.width / 2, Y + c.height / 2))
    outer = max(L["gates"], key=lambda g: g["ring"])["rect"]
    X, Y = iso.pt(outer[0] + outer[2] / 2, outer[1] + outer[3] + 0.9, 0)
    paste_center(signs, chip("정문", "본공장_주황", "글자_어두움"), X, Y)
    groups = {}
    for r in rooms:
        if r["group"]:
            groups.setdefault(r["group"], []).append(r)
    for gname, rs in groups.items():
        bg, fg = ("연구소_청록_밝음", "글자_어두움") if "연구소" in gname else ("본공장_주황_밝음", "글자_어두움")
        c = chip(gname, bg, fg)
        best = None
        order = sorted(range(len(rs)), key=lambda i: abs(i - (len(rs) - 1) / 2))
        for rank, i in enumerate(order):
            sx, sy = rs[i]["sign_px"]
            X, Y = sx, sy - 9 - c.height / 2 - 1
            box = (X - c.width / 2, Y - c.height / 2, X + c.width / 2, Y + c.height / 2)
            cost = sum(_overlap(box, s) for s in sign_rects) * 10 + rank * 5
            if best is None or cost < best[0]:
                best = (cost, X, Y, box)
        _, X, Y, box = best
        paste_center(signs, c, X, Y)
        sign_rects.append(box)
    canvas.alpha_composite(signs)

    # 5) 말풍선 층
    char_rects = {}
    for (who, x, y, d, fr, hl, b) in chars:
        X, Y = iso.pt(x, y)
        char_rects[who] = (X - 8, Y - 22, X + 8, Y + 2)
    for (who, x, y, d, fr, hl, b) in chars:
        if not b:
            continue
        kind, lines, prog = b
        img, (tx, ty) = bubble_img(kind, lines, prog, font_kind="11")
        X, Y = iso.pt(x, y, 0)
        best = None
        for k, (dx, dy) in enumerate([(0, 0), (-24, 0), (24, 0), (-48, 0), (48, 0), (0, -14), (-36, -14),
                                      (36, -14), (-72, 0), (72, 0)]):
            bx = int(round(X - tx + dx))
            by = int(round(Y - 25 - ty + dy))
            rr_ = (bx, by, bx + img.width, by + img.height)
            cost = sum(_overlap(rr_, cr) for w2, cr in char_rects.items() if w2 != who) * 3
            cost += sum(_overlap(rr_, s) for s in sign_rects) * 2 + k * 3
            if best is None or cost < best[0]:
                best = (cost, bx, by, dx, dy)
        _, bx, by, dx, dy = best
        if dx or dy:
            img = _retail(img, kind, tx, int(X - bx), dy)
            by = by
        canvas.alpha_composite(img, (bx, by))
        sign_rects.append((bx, by, bx + img.width, by + img.height))

    bb = canvas.getbbox()
    m = 6
    crop = canvas.crop((bb[0] - m, bb[1] - m, bb[2] + m, bb[3] + m))
    info = {"layout": L, "chars": chars, "iso_origin": (iso.ox - bb[0] + m, iso.oy - bb[1] + m)}
    return crop, info


def _grey_sign(img):
    """빈 실 문패는 옅게."""
    out = img.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (int(r * 0.8 + 236 * 0.2), int(g * 0.8 + 233 * 0.2), int(b * 0.8 + 226 * 0.2), a)
    return out


def _retail(img, kind, tx, nt, dy):
    """말풍선을 옆으로 옮겼을 때 꼬리를 머리 위로 다시 붙인다(위로 올렸으면 꼬리를 늘인다)."""
    tail = SPRITES[f"말풍선/{kind}_꼬리"]["img"]
    body_h = img.height - tail.height + 1
    body = img.crop((0, 0, img.width, body_h))
    # 원래 꼬리 자리 지우고 아래 테두리 복원
    src = nine_render(SPRITES[f"말풍선/{kind}_9칸"]["img"], img.width, body_h, (4, 4, 4, 4))
    body.paste(src.crop((tx - 4, body_h - 4, tx + 4, body_h)), (tx - 4, body_h - 4))
    extra = -dy if dy < 0 else 0
    out = Image.new("RGBA", (img.width, body_h + tail.height - 1 + extra), (0, 0, 0, 0))
    out.alpha_composite(body, (0, 0))
    nt = max(6, min(img.width - 7, nt))
    fill, border, bw, _ = fx_art.BUBBLE_KINDS[kind]
    if extra:
        d = ImageDraw.Draw(out)
        d.rectangle((nt - 1, body_h - 1, nt + 1, body_h + extra), fill=C(border))
        d.line((nt, body_h - 1, nt, body_h + extra - 1), fill=C(fill))
    out.alpha_composite(tail, (nt - 3, body_h - 1 + extra))
    return out
