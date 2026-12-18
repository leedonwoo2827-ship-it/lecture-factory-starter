"""강의 공장 관제 화면 — 시안·스프라이트 시트·좌표 JSON·색표를 한 번에 만든다.

실행:  python3 src/build_factory.py
결과:  out/lecture_factory_sprites_v2.zip (README.md 참고)

그림은 전부 이 폴더의 코드(fx_*.py)가 픽셀 단위로 직접 그린다. 외부 그림·게임 에셋을 쓰지 않는다.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PIL import Image, ImageDraw  # noqa: E402

import fx_core  # noqa: E402
from fx_core import C, OUT, PALETTE, contrast, draw_text, text_w, _FLAT  # noqa: E402
import fx_art  # noqa: E402
import fx_chars  # noqa: E402
import fx_parts2  # noqa: E402
import fx_ring  # noqa: E402
import fx_screen  # noqa: E402
import shutil  # noqa: E402
import zipfile  # noqa: E402

SHEET_W = 1024
PAD = 2

LAYERS = [
    ("바닥", "바닥 타일 32×16, 안전선, 줄 서는 자리"),
    ("벽", "실 반벽(뒤쪽 두 변, 높이 18)·턱(앞쪽 두 변, 높이 5) 구역별, 1차 벽·창문·셔터문·칸막이"),
    ("실", "빈 실(공사 예정) 6×5 통째 그림, 가로·세로 두 가지"),
    ("집기", "작업대·컨베이어·선반·부스·창구 등 (발자국 기준)"),
    ("직원", "직원/{이름}/{방향}/{프레임}, 16×24"),
    ("문패", "실 문패 판(9칸)·성숙도 배지·선반표"),
    ("말풍선", "말풍선 4종(9칸)·꼬리·진행 막대"),
    ("아이콘", "실 아이콘 9×9·상태 아이콘"),
]


# ------------------------------------------------------------------ 시트 묶기
def pack(sprites):
    """직원은 한 사람당 한 줄(4방향×7프레임 = 28칸, 16×24 격자), 나머지는 선반식으로 채운다."""
    placed = {}
    # 1) 직원 격자
    names = [s[0] for s in fx_chars.STAFF]
    cols = len(fx_chars.DIRS) * len(fx_chars.FRAMES)
    gx0, gy0 = PAD, PAD
    for r, who in enumerate(names):
        for di, d in enumerate(fx_chars.DIRS):
            for fi, fr in enumerate(fx_chars.FRAMES):
                key = f"직원/{who}/{d}/{fr}"
                placed[key] = (gx0 + (di * len(fx_chars.FRAMES) + fi) * 16, gy0 + r * 24)
    grid_w = cols * 16
    grid_h = len(names) * 24
    # 2) 나머지: 직원 격자 오른쪽 띠 → 아래 띠
    rest = [(n, v["img"]) for n, v in sprites.items() if n not in placed]
    rest.sort(key=lambda t: (-t[1].height, -t[1].width, t[0]))
    x, y, row_h = grid_w + PAD * 3, PAD, 0
    left = x
    for n, im in rest:
        if x + im.width + PAD > SHEET_W:
            x = left if y + row_h + im.height + PAD * 2 < grid_h else PAD
            y += row_h + PAD
            row_h = 0
            if x == PAD and y < grid_h + PAD:
                y = grid_h + PAD * 2
            if x == left and y + im.height > grid_h:
                x = PAD
                y = max(y, grid_h + PAD * 2)
        placed[n] = (x, y)
        x += im.width + PAD
        row_h = max(row_h, im.height)
    H = max(y + row_h, grid_h) + PAD
    H = (H + 7) // 8 * 8
    sheet = Image.new("RGBA", (SHEET_W, H), (0, 0, 0, 0))
    for n, (px, py) in placed.items():
        sheet.alpha_composite(sprites[n]["img"], (px, py))
    return sheet, placed


def sprite_json(sprites, placed, sheet):
    frames = {}
    for n, v in sprites.items():
        x, y = placed[n]
        im = v["img"]
        e = {"x": x, "y": y, "w": im.width, "h": im.height}
        if v.get("anchor") is not None:
            e["anchor"] = [int(v["anchor"][0]), int(v["anchor"][1])]
        for k, val in v.items():
            if k in ("img", "anchor"):
                continue
            e[k] = val
        frames[n] = e
    meta = {
        "image": "sprites.png",
        "size": [sheet.width, sheet.height],
        "scale": 1,
        "projection": "아이소메트릭 2:1, 화면 X = (x − y) × 16, 화면 Y = (x + y) × 8 − 높이",
        "tile": [32, 16],
        "char": [16, 24],
        "directions": {"↗": "뒤(−y 쪽)", "↘": "앞(+x 쪽)", "↙": "앞(+y 쪽)", "↖": "뒤(−x 쪽)"},
        "frames": fx_chars.FRAMES,
        "frame_note": "걷기1~4를 반복, 일하기1·2를 번갈아. 서기는 대기·멈춤.",
        "layers": [{"이름": a, "설명": b} for a, b in LAYERS],
        "anchor_note": ("anchor = 그 스프라이트를 놓을 기준점(스프라이트 안 좌표). 바닥 타일은 위 꼭짓점(16,0), "
                        "집기는 발자국 원점 격자점(위 꼭짓점), 직원은 발밑(8,22). "
                        "그리기 순서는 발자국 가운데의 (x+y)가 작은 것부터."),
        "slice9_note": "slice9 = [왼, 위, 오른, 아래] 테두리 px. 가운데는 늘리고 모서리는 그대로.",
        "rooms": [r["name"] for r in fx_ring.RING1],
        "line_order": LINE_ORDER,
        "layout_note": "실 배치 규칙과 장면 좌표는 layout.json",
    }
    return {"meta": meta, "frames": frames}


# ------------------------------------------------------------------ 부품 미리보기
LINE_ORDER = ["접수", "창고", "기획", "녹화", "집필", "요약", "아나운서", "편집", "책방", "QA", "출고"]


def checker(w, h, a=(236, 232, 222), b=(226, 221, 209), s=8):
    im = Image.new("RGBA", (w, h), a + (255,))
    d = ImageDraw.Draw(im)
    for yy in range(0, h, s):
        for xx in range(0, w, s):
            if (xx // s + yy // s) % 2:
                d.rectangle((xx, yy, xx + s - 1, yy + s - 1), fill=b + (255,))
    return im


def preview(sheet):
    k = 3
    pad = 12
    # 말풍선 예시 4종
    samples = [
        ("일반", ["SQLD 3장 원고", "집필 중"], 0.62),
        ("승인 요청", ["SQLD 3장 목차안", "결재 부탁드려요"], None),
        ("실패", ["녹화 파일이 깨졌어요", "다시 받아야 해요"], None),
        ("끝", ["SQLD 요약반", "출고 끝"], 1.0),
    ]
    bubbles = [fx_art.bubble_img(kd, ln, pg, font_kind="11")[0] for kd, ln, pg in samples]
    signs = [fx_art.sign_img("집필", "본공장", kind="11"), fx_art.sign_img("집필", "본공장", kind="11", active=True),
             fx_art.sign_img("아나운서실", "공용", kind="11"),
             fx_art.sign_img("쇼츠기획팀", "연구소", "시범", kind="11"),
             fx_art.sign_img("게임기획팀", "연구소", "연구", kind="11"), fx_art.sign_img("새 팀", "연구소", kind="11")]
    staff = [s[0] for s in fx_chars.STAFF]
    title_h = 18
    row1_h = max(b.height for b in bubbles) + 4
    row2_h = max(s.height for s in signs) + 4
    cw = 18
    lab_w = 46
    chars_w = lab_w + cw * 7 * 2 + 10
    chars_h = 26 * len(staff)
    W1 = max(sum(b.width for b in bubbles) + 8 * 3, sum(s.width for s in signs) + 8 * 4, chars_w)
    sheet_scale = 1
    W = max(W1, sheet.width * sheet_scale) + pad * 2
    H = (pad + title_h + row1_h + 6 + row2_h + 10 + title_h + chars_h + 10 + title_h
         + sheet.height * sheet_scale + pad)
    img = Image.new("RGBA", (W, H), C("배경"))
    y = pad
    draw_text(img, (pad, y), "말풍선 4종 · 문패 · 성숙도 배지", "9", C("글자_기본"))
    y += title_h
    x = pad
    for b in bubbles:
        img.alpha_composite(b, (x, y))
        x += b.width + 8
    y += row1_h + 6
    x = pad
    for s in signs:
        img.alpha_composite(s, (x, y))
        x += s.width + 8
    y += row2_h + 10
    draw_text(img, (pad, y), "직원 16명 — 앞(↘) 서기·걷기1~4·일하기1·2 | 뒤(↗) 같은 순서", "9", C("글자_기본"))
    y += title_h
    for r, who in enumerate(staff):
        draw_text(img, (pad, y + r * 26 + 8), who, "7", C("글자_보조"))
        for di, d in enumerate(("↘", "↗")):
            for fi, fr in enumerate(fx_chars.FRAMES):
                fimg = fx_art.SPRITES[f"직원/{who}/{d}/{fr}"]["img"]
                img.alpha_composite(fimg, (pad + lab_w + (di * 7 + fi) * cw + di * 10, y + r * 26))
    y += chars_h + 10
    draw_text(img, (pad, y), "스프라이트 시트 전체(sprites.png, 1배)", "9", C("글자_기본"))
    y += title_h
    bg = checker(sheet.width, sheet.height)
    bg.alpha_composite(sheet)
    img.alpha_composite(bg, (pad, y))
    return img.resize((W * k // 1, H * k // 1), Image.NEAREST) if False else img.resize((W * 2, H * 2), Image.NEAREST)


# ------------------------------------------------------------------ 색표·대비
def contrast_rows():
    rows = []
    for fg, bg, where in fx_screen.UI_TEXT_PAIRS:
        r = contrast(fg, bg)
        rows.append({"글자": fg, "글자_hex": _FLAT.get(fg, fg), "바탕": bg, "바탕_hex": _FLAT.get(bg, bg),
                     "쓰는 곳": where, "대비": round(r, 2), "통과": r >= 4.5})
    return rows


def write_palette(rows):
    with open(os.path.join(OUT, "palette.json"), "w", encoding="utf-8") as f:
        json.dump({"색": PALETTE, "글자_대비": rows}, f, ensure_ascii=False, indent=2)
    L = ["# 색표", "", "모든 색은 `src/fx_core.py`의 PALETTE 한 곳에서 바꿉니다. 바꾼 뒤 스크립트를 다시 돌리면 "
         "캡처·시트·이 표가 함께 바뀝니다.", ""]
    for g, d in PALETTE.items():
        L.append(f"## {g}")
        L.append("")
        L.append("| 이름 | hex |")
        L.append("|---|---|")
        for k, v in d.items():
            L.append(f"| {k} | `{v}` |")
        L.append("")
    L.append("## 글자 대비 검사 (WCAG, 기준 4.5:1 이상)")
    L.append("")
    L.append("| 쓰는 곳 | 글자 | 바탕 | 대비 | 결과 |")
    L.append("|---|---|---|---|---|")
    for r in rows:
        L.append(f"| {r['쓰는 곳']} | {r['글자']} `{r['글자_hex']}` | {r['바탕']} `{r['바탕_hex']}` | "
                 f"{r['대비']:.2f} | {'통과' if r['통과'] else '미달'} |")
    L.append("")
    L.append("참고: 밝은 바탕에서는 주황·파랑·청록·노랑·빨강·초록 강조색을 글자에 그대로 쓰면 4.5:1이 안 나옵니다. "
             "그래서 글자에는 한 단계 진한 `*_글자` 색(예: `본공장_주황_글자 #A8530A`)을 쓰고, 강조색 자체는 띠·선·모자·"
             "단추 바탕에만 씁니다. 주황 단추 위 글자는 진한 남색(`글자_어두움`)입니다.")
    with open(os.path.join(OUT, "색표.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def scene_json(name, info):
    L = info["layout"]
    rooms = []
    for r in L["rooms"]:
        rooms.append({
            "층": r["ring"], "순번": r["index"], "이름": r["name"], "종류": r["kind"],
            "구역": r["zone"] or "빈 실", "배지": r["badge"], "묶음": r["group"],
            "변": r["band"], "rect": list(r["rect"]), "문_방향": r["door_edge"],
            "문_칸": [list(t) for t in r["door_tiles"]],
            "문패_자리": list(r["sign_at"]), "일하는_자리": list(r.get("work_spot", [])) or None,
        })
    return {
        "설명": "지금 상태" if name == "지금" else "미래 예시(실 이름은 예시)",
        "실": rooms,
        "모서리_마당": [list(c) for c in L["corners"]],
        "정문_통로": [{"층": g["ring"], "rect": list(g["rect"])} for g in L["gates"]],
        "복도를_그리는_층": L["corridors"],
        "컨베이어": [[x, y, d] for (x, y, d) in fx_ring.conveyor_tiles(L)],
        "직원": [{"이름": c[0], "x": c[1], "y": c[2], "방향": c[3], "프레임": c[4], "발밑_강조": c[5],
                 "말풍선": ({"종류": c[6][0], "줄": c[6][1], "진행": c[6][2]} if c[6] else None)}
                for c in info["chars"]],
        "지도_1배_크기": list(info["size"]),
        "지도_1배_원점": list(info["iso_origin"]),
    }


def write_layout(path, infos):
    rule = {
        "좌표": "타일 격자. x는 화면 오른쪽 아래(↘), y는 왼쪽 아래(↙). rect = [x, y, 가로, 세로]. 마당 왼쪽 위 = (0, 0).",
        "마당": {"rect": [0, 0, fx_ring.YARD_W, fx_ring.YARD_H], "바닥": "바닥/대기마당_나무",
               "컨베이어": "1층 고리 안쪽(마당 가장자리 한 칸)에만. 문 앞과 정문 앞 칸은 비움. "
                       "방향: 위 변 ↘, 오른 변 ↙, 아래 변 ↖, 왼 변 ↗ (시계 방향으로 돈다)"},
        "실": {"바닥": [6, 5], "설명": "고리를 따라 6칸, 깊이 5칸. 위·아래 변은 6×5, 왼·오른 변은 5×6으로 눕는다.",
              "문": "언제나 안쪽(마당 쪽) 변 가운데 2칸. 아래 변 실 → 문 ↗, 위 변 → ↙, 왼 변 → ↘, 오른 변 → ↖",
              "벽": "뒤쪽 두 변(−y, −x)은 반벽 `벽/반벽_{구역}_↗/↖`, 앞쪽 두 변(+y, +x)은 턱 `벽/턱_{구역}_↙/↘`. "
                   "문 칸은 비우고, 이웃 실 반벽과 겹치는 턱은 빼고 그린다.",
              "구역_바닥": {"본공장": "바닥/본공장_콘크리트_1·2 + 바닥/안전선_본공장_* (회색+주황 선)",
                         "공용": "바닥/공용 + 바닥/안전선_공용_* (회청색+파랑 선)",
                         "연구소": "바닥/연구소_청록 + 바닥/안전선_연구소_* (민트+청록 선)"},
              "문앞": "문 칸에는 안전선 대신 `바닥/문앞_{구역}`",
              "빈_실": "다음에 붙을 자리 미리 보기. 가로 변이면 `실/빈실_공사예정_가로`(6×5), "
                     "세로 변이면 `실/빈실_공사예정_세로`(5×6)을 rect 왼쪽 위 격자점에 놓는다.",
              "문패": "실마다 하나, 문 위. 아래 변 (x+5, y, 높이 26), 위 변 (x+3, y+5, 16), 왼 변 (x+5, y+3, 16), "
                    "오른 변 (x, y+3, 26). 겹치면 위로 10px씩 올린다."},
        "고리": {
            "복도": fx_ring.CORRIDOR, "층_간격": fx_ring.STEP,
            "k층_안쪽_테두리": "e = 6 × (k − 1) 일 때 (−e, −e, 24 + e, 18 + e) = (x0, y0, x1, y1)",
            "칸": {"아래 변": "(x, y1, 6, 5), x = x0, x0+6, … < x1", "왼 변": "(x0−5, y, 5, 6), y = y0, y0+6, … < y1",
                  "위 변": "(x, y0−5, 6, 5)", "오른 변": "(x1, y, 5, 6)"},
            "모서리": "네 모서리 5×5는 실을 두지 않는 통로(작은 마당). 그 다음 칸에 실이 생길 때만 그린다.",
            "정문": f"모든 층 아래 변의 x = {fx_ring.GATE_X}~{fx_ring.GATE_X + 6} 칸은 실 대신 정문 통로(일직선 길)",
            "순서": "정문 바로 왼쪽부터 시계 방향: 아래 변(x 작아지는 쪽) → 왼쪽 아래 모서리 → 왼 변(y 작아지는 쪽) → "
                  "왼쪽 위 모서리 → 위 변(x 커지는 쪽) → 오른쪽 위 모서리 → 오른 변(y 커지는 쪽) → "
                  "오른쪽 아래 모서리 → 아래 변 나머지(정문 오른쪽, x 작아지는 쪽)",
            "층별_칸_수": {f"{k}층": fx_ring.ring_capacity(k) for k in (1, 2, 3, 4)},
            "늘어나는_규칙": "새 실은 마지막 실 다음 칸에 붙고, 그 층이 차면 다음 층 첫 칸(정문 왼쪽)으로 넘어간다(나선).",
            "복도_그리기": "실이 있는 가장 바깥 층보다 안쪽 층들의 바깥 둘레 1칸",
        },
        "실_안_집기": "fx_ring.room_items() 참고. 작업대는 뒤쪽 벽에 붙이고 직원은 작업대 앞에서 ↗(요약·창구는 ↖)를 본다.",
        "그리기_순서": "바닥 → 안전선·문앞·줄 자리 → (반벽·턱·집기·컨베이어·직원을 발자국 가운데 x+y 순) → 문패·층 표시 → 말풍선",
        "1층_순서": [r["name"] for r in fx_ring.RING1],
        "공용_실_처리": "창고·아나운서실은 작업 순서의 그 자리에 공용 실로 하나씩 둔다(이름표 하나). "
                    "안내 데스크와 대표 창구는 정문 양옆.",
    }
    data = {"규칙": rule, "장면": {n: scene_json(n, i) for n, i in infos.items()}}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


FONT_DOC = """# 한글 픽셀 글꼴 제안 (밝은 테마 기준)

시안에 실제로 쓴 글꼴은 **갈무리(Galmuri)** 입니다. 안티에일리어싱을 끄고 정수배로만 키워서 픽셀이 뭉개지지 않습니다.
대체 글꼴로 바뀐 글자는 없습니다(빌드 로그 "대체 글꼴 사용: 없음").

| 순위 | 글꼴 | 라이선스 | 확인한 곳 | 쓰임 |
|---|---|---|---|---|
| 1 (사용) | 갈무리 Galmuri7 / 9 / 11 / 11 Bold | SIL Open Font License 1.1 | 공식 npm 패키지 `galmuri` 2.40.3의 LICENSE (저작권 Lee Minseo), 저장소 github.com/quiple/galmuri | 지도 안 문패·말풍선(11: 12px, 1배), 선반표·배지(7: 8px), 화면 틀(11·9를 2배) |
| 2 | Neo둥근모 (neodgm) | SIL Open Font License 1.1 | 공식 GitHub README (Copyright Eunbin Jeong, 둥근모꼴 바탕) | 고정폭 숫자·시계·사건 기록 |
| 3 | 둥근모꼴 + Fixedsys | 퍼블릭 도메인(만든 이 안내) | 만든 이 블로그 cactus.tistory.com/193 | 옛날 PC 느낌의 굵은 픽셀체 |

## 밝은 테마에서 바뀐 점
- 지도를 1배로 그리게 되어 지도 안 글자를 Galmuri9(10px)에서 **Galmuri11(12px)** 로 한 단계 키웠습니다. 문패·말풍선이 1배에서도 읽힙니다.
- 글자는 진회색 `글자_기본 #2F333B`, 보조 글자는 `글자_보조 #5E6470`. 흰 패널·미색 바탕 모두 4.5:1 이상입니다(색표.md).
- 강조색 글자는 밝은 바탕용 진한 색(`*_글자`)을 씁니다. 굵은 글꼴(11 Bold)은 제목·단추·칩에만 씁니다.
- 흰 바탕에서 픽셀 글꼴이 가늘어 보이면 9 대신 11을 쓰는 것을 권합니다. 크기는 1배·2배처럼 정수배로만.

## 주의할 점
- OFL은 상업적 사용·앱에 넣어 배포가 자유롭습니다. 글꼴 파일을 함께 배포할 때는 라이선스 글(_fonts/Galmuri_OFL.txt)을 같이 넣고, 글꼴 파일만 따로 팔면 안 됩니다. 고쳐서 내보낼 때는 원래 이름("Galmuri")을 쓰면 안 됩니다.
- 둥근모꼴은 만든 이 글에는 "퍼블릭 도메인"이라고 적혀 있지만, 같은 블로그 아래쪽에 CC BY-NC-ND 표시가 함께 있어 관계가 분명하지 않습니다. 사내 서비스에는 1·2번을 권합니다.

## 크기 기준(1배 px)
- Galmuri7 = 8px · Galmuri9 = 10px · Galmuri11 = 12px
- 지도 안(1배): 문패·말풍선 12px, 배지·선반표 8px. 지도를 2배로 키우면 24px / 16px.
- 화면 틀(2배): 제목 24px(11 Bold), 본문 24px(11), 보조·기록 20px(9).
- 말풍선은 2줄, 한 줄 최대 14자 정도(11 기준 한글 168px).
"""

README = """# 강의 공장 관제 화면 — 2차 시안 (밝은 테마 · 나선형 고리 배치)

모든 그림은 `_src/` 코드가 픽셀 단위로 직접 그립니다. 다른 앱·게임 에셋을 쓰지 않습니다.

## 이 zip 풀기
`web\\sprites\\` 폴더에 그대로 풀면 됩니다.
- 맨 위 3개 파일이 바로 쓰는 파일입니다: `sprites.png`, `sprites.json`, `layout.json`
- `_captures/` 화면 캡처 4장·지도 1배 그림·부품 미리보기 (보기용)
- `_docs/` 색표.md, palette.json, 글꼴_제안.md, 이 README
- `_fonts/` 갈무리 글꼴과 OFL 라이선스
- `_src/` 그림을 만드는 파이썬 코드 (`python3 _src/build_factory.py`, Pillow 필요)

## sprites.json
형식은 1차와 같습니다(`meta` + `frames`, 이름 → x, y, w, h, anchor, slice9, footprint …).
새로 생긴 이름:
- `벽/반벽_{본공장|공용|연구소}_↗`, `벽/반벽_…_↖` 실 뒤쪽 벽(높이 18)
- `벽/턱_…_↙`, `벽/턱_…_↘` 실 앞쪽 낮은 턱(높이 5)
- `바닥/문앞_{구역}` 문 칸 매트, `바닥/통로_화살표_{방향}` 정문 통로
- `실/빈실_공사예정_가로`(6×5) / `_세로`(5×6) 빈 실 통째 그림
- `문패/판_활성` 지금 일하는 실의 문패(주황 굵은 테), `집기/발밑_강조` 일하는 직원 발밑 표시

## layout.json
- `규칙`: 실 6×5, 문은 마당 쪽, 복도 1칸, 정문 위치, 칸 순서(시계 방향), 층마다 칸 수, 나선으로 늘어나는 규칙, 문패 자리
- `장면.지금`, `장면.미래`: 위 규칙으로 계산한 실 rect·문 칸·문패 자리·일하는 자리·직원·컨베이어
- 계산 코드는 `_src/fx_ring.py`의 `ring_sequence()`, `build_layout()`입니다. 자동 배치 코드를 맞출 때 그대로 옮기면 됩니다.

## 캡처
| 파일 | 내용 |
|---|---|
| 01_로컬_패널펼침.png | 지금 상태(1층 + 2층 일부), 대화 패널 펼침, 지도 1배 |
| 02_보기전용.png | 「보기 전용」 배지, 입력칸·승인 단추 없음 |
| 03_미래_3층_패널접음.png | 실이 많아진 미래(3층까지, 빈 실 4개), 패널 접음, 지도 1배 전체 |
| 04_로컬_패널접음.png | 지금 상태, 패널 접음. 넓어진 폭에 지도를 2배로 키우고 오른쪽 아래에 전체 지도 |

## 그리는 방법
- 아이소 2:1, 타일 32×16. 화면 X = 원점X + (x − y) × 16, 화면 Y = 원점Y + (x + y) × 8 − 높이.
- 직원 16×24, 발밑 anchor (8,22). `직원/{이름}/{방향}/{프레임}` — 모자 색 = 소속.
- 말풍선 4종(일하는 중·승인 요청·실패·끝)은 `말풍선/{종류}_9칸`을 늘리고 꼬리·진행 막대를 붙입니다.
"""


def main():
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    fx_art.build_all()
    fx_parts2.build_all2()
    fx_chars.build_chars(fx_art.add)
    sprites = fx_art.SPRITES

    stage = os.path.join(OUT, "zip_stage")
    if os.path.isdir(stage):
        shutil.rmtree(stage)
    cap, docs, fonts, src = (os.path.join(stage, d) for d in ("_captures", "_docs", "_fonts", "_src"))
    for d in (cap, docs, fonts, src):
        os.makedirs(d)

    sheet, placed = pack(sprites)
    sheet.save(os.path.join(stage, "sprites.png"))
    js = sprite_json(sprites, placed, sheet)
    with open(os.path.join(stage, "sprites.json"), "w", encoding="utf-8") as f:
        json.dump(js, f, ensure_ascii=False, indent=1)

    infos, maps = {}, {}
    for name in ("지금", "미래"):
        m, info = fx_ring.render_map(name)
        info["size"] = m.size
        infos[name], maps[name] = info, m
        bg = Image.new("RGBA", m.size, C("지도_바탕"))
        bg.alpha_composite(m)
        bg.convert("RGB").save(os.path.join(cap, f"지도_1배_{name}.png"))
    write_layout(os.path.join(stage, "layout.json"), infos)

    now, fut = maps["지금"], maps["미래"]
    ox, oy = infos["지금"]["iso_origin"]
    focus = (ox + (12 - 9) * 16, oy + (12 + 9) * 8)
    shots = {
        "01_로컬_패널펼침.png": fx_screen.render_screen(now),
        "02_보기전용.png": fx_screen.render_screen(now, view_only=True),
        "03_미래_3층_패널접음.png": fx_screen.render_screen(fut, "미래", collapsed=True,
                                                     note="미래 예시 · 3층까지 감긴 모습"),
        "04_로컬_패널접음.png": fx_screen.render_screen(now, collapsed=True, zoom=2, focus=focus),
    }
    for fn, im in shots.items():
        im.convert("RGB").save(os.path.join(cap, fn))
    preview(sheet).save(os.path.join(cap, "부품_미리보기.png"))

    rows = contrast_rows()
    write_palette(rows)
    for fn in ("palette.json", "색표.md"):
        shutil.move(os.path.join(OUT, fn), os.path.join(docs, fn))
    with open(os.path.join(docs, "글꼴_제안.md"), "w", encoding="utf-8") as f:
        f.write(FONT_DOC)
    with open(os.path.join(docs, "README.md"), "w", encoding="utf-8") as f:
        f.write(README)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for fn in os.listdir(fx_core.FONT_DIR):
        if fn.endswith((".ttf", ".txt")):
            shutil.copy(os.path.join(fx_core.FONT_DIR, fn), fonts)
    for fn in sorted(os.listdir(os.path.dirname(os.path.abspath(__file__)))):
        if fn.endswith(".py"):
            shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)), fn), src)

    zpath = os.path.join(OUT, "lecture_factory_sprites_v2.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for dp, _, fns in os.walk(stage):
            for fn in sorted(fns):
                full = os.path.join(dp, fn)
                z.write(full, os.path.relpath(full, stage))

    bad = [r for r in rows if not r["통과"]]
    print(f"스프라이트 {len(sprites)}개, 시트 {sheet.size}")
    print("지도 1배:", {k: v.size for k, v in maps.items()}, "실 수:",
          {k: len(v["layout"]["rooms"]) for k, v in infos.items()})
    print(f"대비 최소 {min(r['대비'] for r in rows):.2f} / 미달 {len(bad)}건")
    for r in bad:
        print("  미달:", r)
    print("대체 글꼴 사용:", fx_core.FONT_FALLBACK_USED or "없음")
    print("zip:", zpath, os.path.getsize(zpath))
    print(f"{time.time() - t0:.1f}초")


if __name__ == "__main__":
    main()
