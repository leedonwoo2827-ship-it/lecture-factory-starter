"""사건 기록 — state/events.jsonl 한 줄 = 한 사건. 화면(로컬·사내망)은 이것만 읽는다.

사건 종류(kind):
  run_start · run_done · run_fail          과정 한 바퀴
  assign                                   감독이 직원에게 일을 줌
  walk                                     직원이 어디로 걷기 시작(to = 실 id 또는 자리 이름)
  arrive                                   도착
  lock_wait · lock_take · lock_free        자원 잠금(gpu · screen · render · disk)
  work_start · progress · work_done        작업과 진행률(pct · msg)
  skip                                     창고 결정으로 그 실 건너뜀
  check                                    실 내장 검사 결과(ok · findings)
  inventory                                창고 재고 조사 결과(items)
  approval_request · approval              사람 결재(id · gate · decision)
  handoff                                  인계(frm → to)
  home                                     대기 마당으로 돌아옴
  chat                                     대화(who · to · text)
  note                                     공장장 메모 · 경고
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime
from pathlib import Path

from . import ROOT


def state_dir() -> Path:
    d = Path(os.environ.get("FACTORY_STATE", ROOT / "state"))
    d.mkdir(parents=True, exist_ok=True)
    return d


class EventLog:
    """덧붙이기 전용 기록. 한 프로세스(로컬 서버)만 쓴다고 가정하고, 프로세스 안에서는 잠금으로 순서를 지킨다."""

    def __init__(self, path: Path | None = None):
        self.path = Path(path or state_dir() / "events.jsonl")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._seq = self._last_seq()

    def _last_seq(self) -> int:
        if not self.path.exists():
            return 0
        last = 0
        with open(self.path, "rb") as f:
            try:
                f.seek(-65536, os.SEEK_END)
            except OSError:
                f.seek(0)
            for line in f.read().splitlines():
                try:
                    last = max(last, int(json.loads(line)["seq"]))
                except Exception:
                    pass
        return last

    def emit(self, kind: str, **fields) -> dict:
        with self._lock:
            self._seq += 1
            ev = {"seq": self._seq, "ts": datetime.now().isoformat(timespec="milliseconds"), "kind": kind}
            ev.update({k: v for k, v in fields.items() if v is not None})
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(ev, ensure_ascii=False) + "\n")
            return ev


class Tail:
    """파일 꼬리 읽기 — 새 줄만 읽어 메모리에 쌓고, 구독자에게 알린다. 로컬·LAN 서버 둘 다 이것을 쓴다."""

    def __init__(self, path: Path | None = None, keep: int = 5000, poll: float = 0.25):
        self.path = Path(path or state_dir() / "events.jsonl")
        self.keep, self.poll = keep, poll
        self.events: list[dict] = []
        self._offset = 0
        self._cond = threading.Condition()
        self._stop = False
        self._listeners = []

    def add_listener(self, fn):
        self._listeners.append(fn)

    def read_new(self) -> list[dict]:
        if not self.path.exists():
            return []
        size = self.path.stat().st_size
        if size < self._offset:  # 파일이 새로 만들어짐
            self._offset = 0
            self.events.clear()
        if size == self._offset:
            return []
        with open(self.path, "rb") as f:
            f.seek(self._offset)
            chunk = f.read()
        cut = chunk.rfind(b"\n")
        if cut < 0:
            return []
        self._offset += cut + 1
        new = []
        for line in chunk[:cut].splitlines():
            try:
                new.append(json.loads(line))
            except Exception:
                continue
        if new:
            with self._cond:
                self.events.extend(new)
                del self.events[:-self.keep]
                self._cond.notify_all()
            for fn in self._listeners:
                for ev in new:
                    fn(ev)
        return new

    def since(self, seq: int) -> list[dict]:
        with self._cond:
            return [e for e in self.events if e["seq"] > seq]

    def wait(self, seq: int, timeout: float = 15.0) -> list[dict]:
        end = time.time() + timeout
        with self._cond:
            while True:
                out = [e for e in self.events if e["seq"] > seq]
                if out or self._stop:
                    return out
                left = end - time.time()
                if left <= 0:
                    return []
                self._cond.wait(left)

    def run_forever(self):
        while not self._stop:
            try:
                self.read_new()
            except Exception:
                pass
            time.sleep(self.poll)

    def start(self):
        self.read_new()
        t = threading.Thread(target=self.run_forever, daemon=True, name="tail")
        t.start()
        return t

    def stop(self):
        self._stop = True
        with self._cond:
            self._cond.notify_all()
