"""명령 위험도 판정 — 명령을 조각으로 나눠 조각마다 판정하고 가장 높은 값을 쓴다.

참고 영상의 교훈: 「항상 허용」이 명령 앞부분만 보면 이어 붙인 명령(a && b)에서 승인이 쏟아진다.
그래서 조각(&&, ||, ;, |, &, 줄바꿈) 단위로 본다. 따옴표 안의 구분자는 자르지 않는다.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config

RANKS = ("worker", "lead", "manager")
DECISIONS = ("auto", "manager", "ceo", "forbid")


def split_command(cmd: str) -> list[str]:
    """따옴표를 지키며 && || ; | & 줄바꿈으로 조각낸다."""
    parts, buf, quote, i = [], [], None, 0
    while i < len(cmd):
        c = cmd[i]
        if quote:
            buf.append(c)
            if c == quote:
                quote = None
            i += 1
            continue
        if c in ("'", '"'):
            quote = c
            buf.append(c)
            i += 1
            continue
        two = cmd[i:i + 2]
        if two in ("&&", "||"):
            parts.append("".join(buf)); buf = []; i += 2; continue
        if c in (";", "|", "&", "\n", "\r"):
            parts.append("".join(buf)); buf = []; i += 1; continue
        buf.append(c)
        i += 1
    parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


@dataclass
class Piece:
    text: str
    level: int
    label: str
    forbid: bool = False


@dataclass
class Verdict:
    command: str
    rank: str
    level: int
    decision: str
    pieces: list[Piece] = field(default_factory=list)

    @property
    def reason(self) -> str:
        top = [p for p in self.pieces if p.level == self.level]
        return " · ".join(dict.fromkeys(p.label for p in top)) or "-"


def _rules():
    cfg = config.permissions()
    compiled = [(re.compile(r["pattern"], re.I), r) for r in cfg.get("rule", [])]
    return compiled, int(cfg["matrix"].get("default", 3))


def grade_piece(text: str) -> Piece:
    rules, default = _rules()
    for rx, r in rules:
        if rx.search(text):
            return Piece(text, int(r["level"]), r["label"], bool(r.get("forbid")))
    return Piece(text, default, "규칙에 없는 명령(기본)")


def judge(cmd: str, rank: str = "worker") -> Verdict:
    if rank not in RANKS:
        raise ValueError(f"모르는 직급: {rank}")
    pieces = [grade_piece(p) for p in split_command(cmd)] or [Piece(cmd, 1, "빈 명령")]
    level = max(p.level for p in pieces)
    if any(p.forbid for p in pieces):
        decision = "forbid"
    else:
        decision = config.permissions()["matrix"][rank][level - 1]
    return Verdict(cmd, rank, level, decision, pieces)


if __name__ == "__main__":  # python -m factory.risk "명령" [직급]
    import sys
    v = judge(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "worker")
    print(f"위험도 {v.level} → {v.decision}  ({v.reason})")
    for p in v.pieces:
        print(f"  [{p.level}] {p.text}  — {p.label}")
