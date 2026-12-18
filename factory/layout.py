"""공장 지도 — 가운데 마당 + 바깥으로 감겨 나가는 나선형 고리 (디자이너 2차 시안 규칙).

- 실은 모두 바닥 6×5칸(고리를 따라 6, 깊이 5). 왼·오른 변에서는 5×6으로 눕는다.
- 1층 고리는 마당(24×18)을 둘러싼다. 층 사이 복도 1칸. 모서리 5×5 는 통로.
- 각 층은 정문(아래 변 x 12~17) 바로 왼쪽에서 시작해 시계 방향으로 채운다.
- org.toml 의 [[room]] 순서대로 앉고, 층이 차면 다음 층으로 넘어간다(나선).
  ring = N 을 적은 실은 그 층의 첫 빈칸부터 앉는다(연구소를 2층에서 시작하게 할 때).
- 문은 언제나 안쪽(마당 쪽). 계산 원본: web/sprites/…/_src/fx_ring.py
"""
from __future__ import annotations

from collections import deque
from functools import lru_cache

from . import config

ALONG, DEPTH = 6, 5
CORRIDOR = 1
YARD_W, YARD_H = 24, 18
GATE_X = 12
STEP = DEPTH + CORRIDOR

ZONE_KR = {"main": "본공장", "shared": "공용", "lab": "연구소"}
FLOOR = {"본공장": ("바닥/본공장_콘크리트_1", "바닥/본공장_콘크리트_2"), "공용": ("바닥/공용", "바닥/공용"),
         "연구소": ("바닥/연구소_청록", "바닥/연구소_청록")}
DOOR_EDGE = {"bottom": "↗", "top": "↙", "left": "↘", "right": "↖"}

# 스프라이트 발자국(fx 시트의 footprint) — 깊이 정렬에 쓴다
FOOT = {"집기/작업대": (2, 1), "집기/작업대_세로": (1, 2), "집기/작업대_요약": (1, 2), "집기/철제선반": (2, 1),
        "집기/완성품선반_SQLD": (2, 1), "집기/완성품선반_컴활": (2, 1), "집기/완성품선반_정처": (2, 1),
        "집기/벤치": (2, 1), "집기/녹음부스_뒤": (2, 2), "집기/녹음부스_앞": (2, 2), "집기/발음사전_책상": (2, 1),
        "집기/안내데스크": (2, 1), "집기/대표창구": (1, 2), "집기/컨베이어_소형": (2, 1)}
for _k in ("접수", "기획", "녹화", "집필", "편집", "책방", "QA", "출고"):
    FOOT["집기/작업대_" + _k] = (2, 1)

YARD_PROPS = [("집기/벤치", 4, 4), ("집기/벤치", 16, 4), ("집기/벤치", 4, 12), ("집기/벤치", 16, 12),
              ("집기/자판기", 10.6, 1.4), ("집기/자판기", 11.7, 1.4), ("집기/휴지통", 13.0, 1.6),
              ("집기/화분", 1.4, 1.4), ("집기/화분", 21.6, 1.4), ("집기/화분", 1.4, 15.6), ("집기/화분", 21.6, 15.6),
              ("집기/화분", 11.0, 6.6), ("집기/화분", 12.0, 11.4)]
IDLE_SPOTS = [(4.5, 5.6), (6.3, 5.5), (16.5, 5.6), (18.2, 5.3), (4.4, 13.6), (6.4, 13.4), (16.6, 13.6),
              (18.3, 13.2), (9.5, 9.0), (11.0, 9.7), (13.3, 8.8), (8.6, 11.3), (14.5, 11.0), (9.4, 14.6),
              (14.6, 14.4), (7.6, 8.4), (19.6, 9.4), (3.4, 9.5), (20.4, 4.4), (12.6, 15.2)]


def foot(name):
    return FOOT.get(name, (1, 1))


# ------------------------------------------------------------------ 자리 계산
def ring_inner(k):
    e = STEP * (k - 1)
    return (-e, -e, YARD_W + e, YARD_H + e)


def ring_sequence(k):
    """k층의 칸 순서(정문 바로 왼쪽부터 시계 방향). ('corner', rect) 포함."""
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
    return seq, (GATE_X, y1, A, D)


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


def outside_of_door(band, t):
    """문 칸에서 한 칸 바깥(마당·복도 쪽)."""
    x, y = t
    return {"bottom": (x, y - 1), "top": (x, y + 1), "left": (x + 1, y), "right": (x - 1, y)}[band]


# ------------------------------------------------------------------ 실 안 집기
def room_items(r):
    """[(스프라이트, x, y, z)], 일하는 자리 (x, y, 방향)."""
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

    main_bench = {"접수", "기획", "녹화", "집필", "편집", "책방", "QA", "출고"}
    extras = {"접수": [("서류선반", PA), ("화분", PC)], "기획": [("화이트보드", PA), ("화분", PC)],
              "녹화": [("카메라_삼각대", PA), ("조명", PB)], "집필": [("서류선반", PA), ("화분", PB)],
              "편집": [("서류선반", PA), ("화분", PB)], "책방": [("책장", PA), ("책장", PB)],
              "QA": [("화이트보드", PA), ("서류선반", PB)], "출고": [("팔레트_상자", PA), ("팔레트_상자", PC)]}
    if kind in main_bench:
        put("집기/작업대_" + kind, bench)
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
        put("집기/녹음부스_뒤", (rx + 0.3, ry + 0.3))
        put("집기/녹음부스_앞", (rx + 0.3, ry + 0.3))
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
        lvl = r.get("level")
        if lvl == "연구":
            put("집기/화이트보드", PA)
            put("집기/견본상자", (bench[0] + 1.3, bench[1] + 0.25), 12)
        elif lvl == "시범":
            put("집기/선반_한칸", PB)
            put("집기/화분", PC)
        elif lvl == "양산":
            put("집기/컨베이어_소형", (rx + 0.4, ry + rh - 1.6) if band != "left" else (rx + 0.3, ry + rh - 1.5))
            put("집기/선반_한칸", PB)
    elif kind == "공사팀":
        put("집기/작업대", bench)
        put("집기/공사예정_표지", (rx + rw / 2 - 0.5, ry + rh / 2 - 0.2))
        put("집기/고깔", (rx + 0.6, ry + rh - 1.1))
        put("집기/고깔", (rx + rw - 1.4, ry + rh - 1.1))
    return items, spot


SHELF = "집기/책장"          # 실마다 보관 책꽂이 = 그 실 산물의 드라이브(NAS) 보관함
SHELF_MAX = {"창고": 0, "공사팀": 0}
# 마당 한가운데 원통형 유리 엘리베이터 = 지하 보관층(드라이브·NAS). 층 수 한도 없음 → 리소스가 끝없이 늘 수 있다는 표시
LIFT = (11, 8, 2, 2)


def room_shelves(r, items, spot, queue):
    """빈 벽을 따라 책꽂이(1×1)를 놓는다. 문·문 앞 한 칸·일하는 자리·줄 자리·집기 칸은 피함.
    문에서 먼 칸부터. 칸마다 [x, y] (정수 칸)."""
    rx, ry, rw, rh = r["rect"]
    n = SHELF_MAX.get(r["kind"], 2)
    if not n:
        return []
    busy = set()
    for (name, x, y, _z) in items:
        fw, fh = foot(name)
        for bx in range(int(x), int(x + fw - 0.01) + 1):
            for by in range(int(y), int(y + fh - 0.01) + 1):
                busy.add((bx, by))
    sx, sy = int(spot[0]), int(spot[1])
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            busy.add((sx + dx, sy + dy))
    for t in queue:
        busy.add(tuple(t))
    doors = [tuple(t) for t in door_tiles(r["band"], r["rect"])]
    for (tx, ty) in doors:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                busy.add((tx + dx, ty + dy))
    edge = [(x, y) for x in range(rx, rx + rw) for y in range(ry, ry + rh)
            if x in (rx, rx + rw - 1) or y in (ry, ry + rh - 1)]
    dc = (sum(t[0] for t in doors) / 2, sum(t[1] for t in doors) / 2)
    edge.sort(key=lambda t: -(abs(t[0] - dc[0]) + abs(t[1] - dc[1])))
    out = []
    for t in edge:
        if t in busy:
            continue
        out.append([t[0], t[1]])
        if len(out) >= n:
            break
    return out


def room_queue(r):
    """줄 자리 스프라이트와 칸(앞사람부터)."""
    rx, ry, rw, rh = r["rect"]
    if r["kind"] == "창구":
        return "바닥/줄자리_결재", [(rx + 2, ry + 2), (rx + 3, ry + 2), (rx + 4, ry + 2), (rx + 5, ry + 2)]
    if r["kind"] == "아나운서실":
        return "바닥/줄자리_목소리", [(rx + 5, ry + 2), (rx + 5, ry + 3), (rx + 4, ry + 3)]
    return None, []


# 배지(PoC·알파·베타·정식) → 실 안 꾸밈 단계(디자이너 그림의 연구·시범·양산)
LEVEL = {"PoC": "연구", "알파": "시범", "베타": "시범", "정식": "양산"}


# ------------------------------------------------------------------ 배치
def place_rooms(entries, preview=1):
    """entries 순서대로 나선 칸에 앉힌다. 마지막에 빈 실(공사 예정) 미리보기 preview 개."""
    slots = []          # (k, band, rect, corner_before)
    k = 1
    taken_rooms = []
    queue = list(entries) + [None] * preview
    while queue:
        seq, _gate = ring_sequence(k)
        pending = None
        for band, rect in seq:
            if band == "corner":
                pending = rect
                continue
            if not queue:
                break
            e = queue[0]
            if e is not None and e.get("ring", 0) > k:
                break                      # 이 실은 더 바깥 층부터
            queue.pop(0)
            slots.append((k, band, rect, pending))
            pending = None
            taken_rooms.append(e)
        k += 1
        if k > 12:
            raise ValueError("실이 너무 많음(12층 초과)")
    out, corners = [], []
    count = {}
    for (k, band, rect, corner), e in zip(slots, taken_rooms):
        if corner:
            corners.append(corner)
        count[k] = count.get(k, 0) + 1
        r = dict(e) if e else {"id": f"_empty{len(out)}", "name": "빈 실(공사 예정)", "label": "빈 실(공사 예정)",
                                 "zone": None, "kind": "빈 실", "empty": True}
        r.update({"ring": k, "index": count[k], "band": band, "rect": list(rect), "door_edge": DOOR_EDGE[band],
                  "door_tiles": [list(t) for t in door_tiles(band, rect)], "sign_at": list(door_point(band, rect))})
        out.append(r)
    return out, corners


def corridor_tiles(k):
    x0, y0, x1, y1 = ring_inner(k)
    ox0, oy0, ox1, oy1 = x0 - DEPTH, y0 - DEPTH, x1 + DEPTH, y1 + DEPTH
    return [(x, y) for x in range(ox0 - 1, ox1 + 1) for y in range(oy0 - 1, oy1 + 1)
            if not (ox0 <= x < ox1 and oy0 <= y < oy1)]


def conveyor_tiles(rooms):
    gaps = set()
    for r in rooms:
        if r["ring"] != 1:
            continue
        for (tx, ty) in r["door_tiles"]:
            gaps.add({"bottom": (tx, YARD_H - 1), "top": (tx, 0), "left": (0, ty), "right": (YARD_W - 1, ty)}[r["band"]])
    for x in range(GATE_X + 1, GATE_X + ALONG - 1):
        gaps.add((x, YARD_H - 1))
    tiles = [(x, 0, "↘") for x in range(YARD_W)]
    tiles += [(YARD_W - 1, y, "↙") for y in range(1, YARD_H)]
    tiles += [(x, YARD_H - 1, "↖") for x in range(YARD_W - 2, -1, -1)]
    tiles += [(0, y, "↗") for y in range(YARD_H - 2, 0, -1)]
    return [(x, y, d) for (x, y, d) in tiles if (x, y) not in gaps]


def _entries_from_org():
    org = config.org()
    out = []
    for r in org["room"]:
        e = {k: r[k] for k in ("id", "name", "kind") if k in r}
        e["label"] = r.get("label", r["name"])
        e["zone"] = ZONE_KR.get(r["zone"], r["zone"])
        for k in ("badge", "group", "note", "ring"):
            if k in r:
                e[k] = r[k]
        if "badge" in r:
            e["level"] = LEVEL.get(r["badge"], "연구")
        out.append(e)
    return out, org.get("layout", {}).get("preview_empty", 1)


def build(entries=None, preview=None):
    if entries is None:
        entries, pv = _entries_from_org()
        preview = pv if preview is None else preview
    rooms, corners = place_rooms(entries, 1 if preview is None else preview)
    maxk = max(r["ring"] for r in rooms)
    # 바닥
    floor, region = {}, {}
    for x in range(YARD_W):
        for y in range(YARD_H):
            floor[(x, y)] = "바닥/대기마당_나무"
            region[(x, y)] = "yard"
    for k in range(1, maxk):
        for t in corridor_tiles(k):
            floor[t] = "바닥/통로_콘크리트"
            region[t] = "open"
    gates = []
    for k in range(1, maxk + 1):
        gx, gy, gw, gh = ring_sequence(k)[1]
        gates.append({"ring": k, "rect": [gx, gy, gw, gh]})
        for x in range(gx, gx + gw):
            for y in range(gy, gy + gh):
                floor[(x, y)] = "바닥/통로_화살표_↗" if x in (gx + 2, gx + 3) else "바닥/통로_콘크리트"
                region[(x, y)] = "open"
    for (cx, cy, cw, ch) in corners:
        for x in range(cx, cx + cw):
            for y in range(cy, cy + ch):
                floor[(x, y)] = "바닥/통로_콘크리트"
                region[(x, y)] = "open"
    overlay = []      # 실 바닥 위 선·문 매트·줄 자리
    for r in rooms:
        rx, ry, rw, rh = r["rect"]
        for x in range(rx, rx + rw):
            for y in range(ry, ry + rh):
                if r["zone"]:
                    a, b = FLOOR[r["zone"]]
                    floor[(x, y)] = a if (x * 7 + y * 3) % 5 else b
                    region[(x, y)] = r["id"]
                else:
                    floor.pop((x, y), None)
                    region.pop((x, y), None)
        if not r["zone"]:
            continue
        z = r["zone"]
        doors = {tuple(t) for t in r["door_tiles"]}
        for x in range(rx, rx + rw):
            for y in range(ry, ry + rh):
                if (x, y) in doors:
                    overlay.append([f"바닥/문앞_{z}", x, y])
                    continue
                if y == ry:
                    overlay.append([f"바닥/안전선_{z}_↗", x, y])
                if y == ry + rh - 1:
                    overlay.append([f"바닥/안전선_{z}_↙", x, y])
                if x == rx:
                    overlay.append([f"바닥/안전선_{z}_↖", x, y])
                if x == rx + rw - 1:
                    overlay.append([f"바닥/안전선_{z}_↘", x, y])
        qn, qt = room_queue(r)
        r["queue"] = [list(t) for t in qt]
        for (x, y) in qt:
            overlay.append([qn, x, y])

    # 세우는 것(깊이 키, 이름, x, y, z)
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
            items.append([rx + ry + 0.2, f"실/빈실_공사예정_{tag}", rx, ry, 0])
            r["work_spot"] = [rx + rw / 2, ry + rh / 2, "↗"]
            continue
        z = r["zone"]
        doors = {tuple(t) for t in r["door_tiles"]}
        de = r["door_edge"]
        for x in range(rx, rx + rw):
            if not (de == "↗" and (x, ry) in doors):
                items.append([x + ry + 0.49, f"벽/반벽_{z}_↗", x, ry, 0])
            yb = ry + rh
            if ("h", x, yb) not in wall_edges and not (de == "↙" and (x, yb - 1) in doors):
                items.append([x + yb + 0.5, f"벽/턱_{z}_↙", x, yb - 1, 0])
        for y in range(ry, ry + rh):
            if not (de == "↖" and (rx, y) in doors):
                items.append([rx + y + 0.49, f"벽/반벽_{z}_↖", rx, y, 0])
            xb = rx + rw
            if ("v", xb, y) not in wall_edges and not (de == "↘" and (xb - 1, y) in doors):
                items.append([xb + y + 0.5, f"벽/턱_{z}_↘", xb - 1, y, 0])
        its, spot = room_items(r)
        r["work_spot"] = list(spot)
        r["shelves"] = room_shelves(r, its, spot, r.get("queue", []))
        its = its + [(SHELF, x + 0.15, y + 0.15, 0) for (x, y) in r["shelves"]]
        for (name, x, y, zz) in its:
            fw, fh = foot(name)
            if name.endswith("녹음부스_뒤"):
                key = x + y + 0.5
            elif name.endswith("녹음부스_앞"):
                key = x + y + 2.6
            else:
                key = x + fw / 2 + y + fh / 2 + (0.05 if zz else 0)
            items.append([key, name, x, y, zz])
    conveyor = conveyor_tiles(rooms)
    for (x, y, d) in conveyor:
        items.append([x + y + 0.9, f"집기/컨베이어_{d}_1", x, y, 0])
    blocked = {(x, y) for (x, y, _d) in conveyor}
    for (name, x, y) in YARD_PROPS:
        fw, fh = foot(name)
        items.append([x + fw / 2 + y + fh / 2, name, x, y, 0])
        if name in ("집기/벤치", "집기/자판기"):          # 화분·휴지통은 작아서 막지 않음
            for bx in range(int(x + 0.5), int(x + fw - 0.5) + 1):
                for by in range(int(y + 0.5), int(y + fh - 0.5) + 1):
                    blocked.add((bx, by))
    lx, ly, lw, lh = LIFT
    items.append([lx + ly + lw / 2 + lh / 2 + 0.5, "_엘리베이터", lx + lw / 2, ly + lh / 2, 0])
    for bx in range(lx, lx + lw):
        for by in range(ly, ly + lh):
            blocked.add((bx, by))
    for (cx, cy, cw, ch) in corners:
        items.append([cx + cy + 5, "집기/화분", cx + 2.0, cy + 2.0, 0])
    items.sort(key=lambda t: t[0])

    # 걷는 칸: region 이 있는 칸 − 막힌 칸. 실 ↔ 바깥은 문 칸으로만.
    walk = {f"{x},{y}": reg for (x, y), reg in region.items() if (x, y) not in blocked}
    doors = {}          # 문 칸 → [실, 바깥 칸 x, y] (문은 바깥 칸 쪽으로만 드나듦)
    for r in rooms:
        if r["zone"]:
            for t in r["door_tiles"]:
                ox, oy = outside_of_door(r["band"], t)
                doors[f"{t[0]},{t[1]}"] = [r["id"], ox, oy]
    xs = [x for x, _ in floor] + [r["rect"][0] for r in rooms] + [r["rect"][0] + r["rect"][2] for r in rooms]
    ys = [y for _, y in floor] + [r["rect"][1] for r in rooms] + [r["rect"][1] + r["rect"][3] for r in rooms]
    groups = {}
    for r in rooms:
        if r.get("group"):
            groups.setdefault(r["group"], []).append(r["id"])
    return {
        "rooms": rooms, "corners": [list(c) for c in corners], "gates": gates, "rings": maxk,
        "floor": [[n, x, y] for (x, y), n in floor.items()], "overlay": overlay, "items": items,
        "conveyor": [list(c) for c in conveyor], "yard": [YARD_W, YARD_H],
        "walk": walk, "doors": doors, "lift": list(LIFT),
        "homes": [list(s) for s in IDLE_SPOTS
                  if not any(abs(s[0] - (lx + 1)) < 2.2 and abs(s[1] - (ly + 1)) < 2.2 for _ in [0])
                  and (int(s[0]), int(s[1])) not in blocked],
        "groups": groups, "bounds": [min(xs), min(ys), max(xs) + 1, max(ys) + 1],
    }


@lru_cache(maxsize=1)
def scene():
    return build()


# ------------------------------------------------------------------ 길찾기(시험·검증용 — web/office.js 와 같은 규칙)
def can_step(L, a, b):
    ka, kb = f"{a[0]},{a[1]}", f"{b[0]},{b[1]}"
    ra, rb = L["walk"].get(ka), L["walk"].get(kb)
    if ra is None or rb is None:
        return False
    if ra == rb:
        return True
    outside = ("yard", "open")
    if ra in outside and rb in outside:
        return True
    # 실 ↔ 바깥: 실 쪽 칸이 그 실의 문 칸이고, 바깥 칸이 문 바로 앞이어야
    if ra in outside:
        a, b = b, a
        ra, rb = rb, ra
        ka, kb = kb, ka
    d = L["doors"].get(ka)
    return rb in outside and d is not None and d[0] == ra and (d[1], d[2]) == tuple(b)


def path(L, start, goal):
    start, goal = tuple(start), tuple(goal)
    prev = {start: None}
    q = deque([start])
    while q:
        cur = q.popleft()
        if cur == goal:
            break
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = (cur[0] + dx, cur[1] + dy)
            if nb in prev or not can_step(L, cur, nb):
                continue
            prev[nb] = cur
            q.append(nb)
    if goal not in prev:
        return None
    out, cur = [], goal
    while cur is not None:
        out.append(cur)
        cur = prev[cur]
    return out[::-1]
