"""감독(공장장의 손) — 과정 하나를 경로(routes.toml)대로 흘린다. 한 번에 한 명만 일한다.

오늘은 dry-run 만: 명령은 실제로 부르지 않고, 그 명령의 위험도 판정·잠금·결재·인계·진행률을 사건으로 남긴다.
실제 실행(real=true 인 명령)은 P4 에서 붙인다.
"""
from __future__ import annotations

import threading
import time
import uuid

from . import config, risk
from .events import EventLog
from .locks import LockBoard, external_gpu_users

# 결재가 일 「전」에 필요한 관문(나머지는 일을 마친 뒤 결재)
GATES_BEFORE = {"녹화 시작"}

# dry-run 에서 실 내장 검사가 내는 견본 결과(실제 검사는 P3·QA 단계에서)
SAMPLE_CHECKS = {
    "announcer": {"ok": False, "fixed": 2, "findings": [
        {"where": "실습 L07 03:12", "why": "받아쓰기 다름 — 「DB 2」 띄어쓰기(사전 규칙 밖)", "auto": "재합성 2회 뒤 남음"},
    ]},
    "editing": {"ok": True, "fixed": 0, "findings": []},
    "writing": {"ok": True, "fixed": 1, "findings": []},
    "qa": {"ok": False, "fixed": 0, "findings": [
        {"where": "해설북 sqld-m03-p2 00:41", "why": "무음 2.8초", "auto": "볼 곳 목록"},
    ]},
}


class Stopped(Exception):
    pass


class Supervisor:
    def __init__(self, log: EventLog | None = None, speed: float = 1.0, auto_approve: bool = False,
                 walk_s: float = 3.0, gpu_probe=external_gpu_users):
        self.log = log or EventLog()
        self.speed = max(0.01, float(speed))
        self.auto_approve = auto_approve
        self.walk_s = walk_s
        self.gpu_probe = gpu_probe
        self.locks = LockBoard()
        self._pending: dict[str, dict] = {}
        self._plock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self.run_id: str | None = None

    # ---------- 밖에서 부르는 것 ----------
    @property
    def busy(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self, course: str, route: str, dry_run: bool = True, job: str | None = None, book: str | None = None) -> str:
        if self.busy:
            raise RuntimeError("이미 한 과정이 돌고 있습니다 — 공장은 한 번에 한 과정")
        if route not in config.routes()["routes"]:
            raise ValueError(f"모르는 경로: {route}")
        if not dry_run:
            raise NotImplementedError("실제 실행은 아직 열지 않았습니다(오늘은 dry-run 만)")
        self._stop.clear()
        self.run_id = time.strftime("%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
        args = dict(course=course, route=route, job=job or course, book=book or "-")
        self._thread = threading.Thread(target=self._run_safe, kwargs=args, daemon=True, name="supervisor")
        self._thread.start()
        return self.run_id

    def stop(self):
        self._stop.set()
        with self._plock:
            for p in self._pending.values():
                p["decision"] = p["decision"] or "stop"
                p["event"].set()

    def join(self, timeout=None):
        if self._thread:
            self._thread.join(timeout)

    def pending(self) -> list[dict]:
        with self._plock:
            return [{k: v for k, v in p.items() if k != "event"} for p in self._pending.values() if not p["decision"]]

    def approve(self, approval_id: str, decision: str = "ok", by: str = "대표") -> bool:
        if decision not in ("ok", "redo", "stop"):
            raise ValueError("decision 은 ok · redo · stop")
        with self._plock:
            p = self._pending.get(approval_id)
            if not p or p["decision"]:
                return False
            p["decision"], p["by"] = decision, by
            p["event"].set()
            return True

    # ---------- 속 ----------
    def _sleep(self, seconds: float):
        if self._stop.wait(seconds / self.speed):
            raise Stopped()

    def _ask(self, gate: str, worker: str, room: str, msg: str) -> str:
        aid = uuid.uuid4().hex[:8]
        ev = threading.Event()
        with self._plock:
            self._pending[aid] = {"id": aid, "gate": gate, "worker": worker, "room": room, "msg": msg,
                                  "run": self.run_id, "decision": None, "event": ev}
        self.log.emit("walk", run=self.run_id, worker=worker, to="ceo_queue")
        self._sleep(self.walk_s)
        self.log.emit("approval_request", run=self.run_id, id=aid, gate=gate, worker=worker, room=room, msg=msg)
        if self.auto_approve:
            threading.Timer(1.0 / self.speed, self.approve, args=(aid, "ok", "자동(시험)")).start()
        while not ev.wait(0.2):
            if self._stop.is_set():
                break
        with self._plock:
            p = self._pending.pop(aid)
        decision = p["decision"] or "stop"
        self.log.emit("approval", run=self.run_id, id=aid, gate=gate, worker=worker, decision=decision, by=p.get("by", "-"))
        if decision == "stop":
            raise Stopped()
        return decision

    def _run_safe(self, **kw):
        try:
            self._run(**kw)
        except Stopped:
            self.log.emit("run_fail", run=self.run_id, course=kw["course"], msg="멈춤", stopped=True)
            self._home_all()
        except Exception as e:  # 감독이 죽어도 화면엔 남게
            self.log.emit("run_fail", run=self.run_id, course=kw["course"], msg=f"감독 오류: {e!r}")
            self._home_all()
        finally:
            for n, who in list(self.locks.snapshot().items()):
                self.locks.free([n], who)

    def _home_all(self):
        for s in config.org()["staff"]:
            self.log.emit("home", run=self.run_id, worker=s["id"], quiet=True)

    def _run(self, course: str, route: str, job: str, book: str):
        rt = config.routes()["routes"][route]
        staff = config.staff_by_id()
        rooms = config.room_by_id()
        acts = config.commands()
        stations = rt["stations"]
        self.log.emit("run_start", run=self.run_id, course=course, route=route, route_name=rt["name"], dry=True,
                      stations=[s["room"] for s in stations])
        tags: set[str] | None = None  # 창고가 정하기 전엔 모름 → 다 들름
        sample = config.routes().get("inventory_sample", {}).get(route) or config.routes().get("inventory_sample", {}).get(course)

        for i, st in enumerate(stations):
            room, wid = st["room"], st["worker"]
            w = staff[wid]
            needs = set(st.get("needs", []))
            if needs and tags is not None and not (tags & needs):
                self.log.emit("skip", run=self.run_id, room=room, worker=wid,
                              msg=f"{rooms[room]['name']} 건너뜀 — 창고: 다시 할 일 없음")
                continue

            act = acts[st["action"]]
            cmd = act["cmd"].format(job=job, book=book, only="(전부)", exam=course, target="-")
            v = risk.judge(cmd, w["rank"])
            self.log.emit("assign", run=self.run_id, worker=wid, room=room, action=st["action"], desc=act["desc"],
                          cmd=cmd, cwd=act.get("cwd"), risk=v.level, decision=v.decision, reason=v.reason)
            if v.decision == "forbid":
                self.log.emit("run_fail", run=self.run_id, course=course, msg=f"금지된 명령: {v.reason}")
                return
            if v.decision == "manager":
                self.log.emit("approval", run=self.run_id, id="-", gate="1차 결재", worker=wid, decision="ok", by="공장장",
                              msg=f"위험도 {v.level} · {v.reason}")

            gate = st.get("gate")
            if gate in GATES_BEFORE:
                self._ask(gate, wid, room, f"{rooms[room]['name']}: {act['desc']}")
            elif v.decision == "ceo" and not gate:
                self._ask("실행 결재", wid, room, f"위험도 {v.level} · {v.reason}")

            self.log.emit("walk", run=self.run_id, worker=wid, to=room)
            self._sleep(self.walk_s)
            self.log.emit("arrive", run=self.run_id, worker=wid, room=room)

            held = self._take_locks(st.get("locks", []), wid, room)
            try:
                while True:
                    self._work(st, wid, room)
                    if room == "warehouse":
                        tags = self._inventory(sample)
                    self._check(room, wid)
                    self.log.emit("work_done", run=self.run_id, worker=wid, room=room)
                    if gate and gate not in GATES_BEFORE:
                        decision = self._ask(gate, wid, room, f"{rooms[room]['name']} 끝 — {gate} 부탁드립니다")
                        if decision == "redo":
                            self.log.emit("note", run=self.run_id, worker=wid, msg=f"{rooms[room]['name']} 다시")
                            self.log.emit("walk", run=self.run_id, worker=wid, to=room)
                            self._sleep(self.walk_s)
                            continue
                    break
            finally:
                for n in held:
                    self.locks.free([n], wid)
                    self.log.emit("lock_free", run=self.run_id, worker=wid, lock=n)

            nxt = self._next_worker(stations, i, tags)
            if nxt:
                self.log.emit("handoff", run=self.run_id, frm=wid, to=nxt, msg=f"{w['name']} → {staff[nxt]['name']}")
            self.log.emit("walk", run=self.run_id, worker=wid, to="yard")
            self._sleep(self.walk_s * 0.5)
            self.log.emit("home", run=self.run_id, worker=wid)

        self.log.emit("run_done", run=self.run_id, course=course, msg=f"{rt['name']} dry-run 끝")

    def _next_worker(self, stations, i, tags):
        for st in stations[i + 1:]:
            needs = set(st.get("needs", []))
            if needs and tags is not None and not (tags & needs):
                continue
            return st["worker"]
        return None

    def _take_locks(self, names, wid, room) -> list[str]:
        held = []
        if not names:
            return held
        free_gb = self.locks.disk_free_gb()
        if free_gb is not None and free_gb < self.locks.disk_min_gb:
            self.log.emit("note", run=self.run_id, worker=wid, level="warn",
                          msg=f"D 여유 {free_gb:.0f}GB < {self.locks.disk_min_gb:.0f}GB — 실제 실행이면 들어가지 않음")
        if "gpu" in names:
            outside = self.gpu_probe()
            if outside:
                self.log.emit("lock_wait", run=self.run_id, worker=wid, lock="gpu", room=room,
                              msg=f"바깥 GPU 사용 중({', '.join(sorted(set(outside)))}) — 실제면 줄 서서 기다림, dry-run 이라 잠깐만")
                self.log.emit("walk", run=self.run_id, worker=wid, to="announcer_queue")
                self._sleep(self.walk_s)
                self.log.emit("walk", run=self.run_id, worker=wid, to=room)
                self._sleep(self.walk_s * 0.6)
        for n in names:
            if not self.locks.try_take([n], wid):
                self.log.emit("lock_wait", run=self.run_id, worker=wid, lock=n, room=room, msg=f"{n} 잠금 기다림")
                while not self.locks.take([n], wid, timeout=0.2):
                    if self._stop.is_set():
                        raise Stopped()
            held.append(n)
            self.log.emit("lock_take", run=self.run_id, worker=wid, lock=n, room=room)
        return held

    def _work(self, st, wid, room):
        steps = st.get("steps") or ["작업"]
        dur = float(st.get("dur", 6))
        self.log.emit("work_start", run=self.run_id, worker=wid, room=room, msg=steps[0], pct=0)
        per = dur / len(steps)
        for k, step in enumerate(steps):
            self.log.emit("progress", run=self.run_id, worker=wid, room=room, msg=step, pct=round(100 * k / len(steps)))
            self._sleep(per / 2)
            self.log.emit("progress", run=self.run_id, worker=wid, room=room, msg=step,
                          pct=round(100 * (k + 0.5) / len(steps)))
            self._sleep(per / 2)
        self.log.emit("progress", run=self.run_id, worker=wid, room=room, msg=steps[-1], pct=100)

    def _inventory(self, sample) -> set[str]:
        if not sample:
            self.log.emit("inventory", run=self.run_id, items=[], msg="재고 없음 — 새 과정: 모든 실을 들름")
            return {"record", "write", "summary", "voice", "edit", "book"}
        items = sample["items"]
        tags = set()
        for it in items:
            tags.update(it.get("tags", []))
        keep = sum(1 for it in items if it["decision"] == "그대로")
        self.log.emit("inventory", run=self.run_id, items=items,
                      msg=f"재고 {len(items)}건 — 그대로 {keep} · 다시/확인 {len(items) - keep}")
        return tags

    def _check(self, room, wid):
        res = SAMPLE_CHECKS.get(room)
        if not res:
            return
        self.log.emit("check", run=self.run_id, worker=wid, room=room, ok=res["ok"], fixed=res["fixed"],
                      findings=res["findings"], sample=True)
