import os
import tempfile
import threading
import time
import unittest
from pathlib import Path


class DryRunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["FACTORY_STATE"] = self.tmp.name
        from factory.events import EventLog
        from factory.supervisor import Supervisor
        self.log = EventLog(Path(self.tmp.name) / "events.jsonl")
        self.sup = Supervisor(self.log, speed=400, walk_s=1.0, gpu_probe=lambda: ["python.exe"])

    def tearDown(self):
        self.sup.stop()
        self.sup.join(5)
        self.tmp.cleanup()
        os.environ.pop("FACTORY_STATE", None)

    def events(self):
        import json
        return [json.loads(l) for l in (Path(self.tmp.name) / "events.jsonl").read_text(encoding="utf-8").splitlines()]

    def approver(self, seen):
        def run():
            while self.sup.busy:
                for p in self.sup.pending():
                    seen.append(p["gate"])
                    self.sup.approve(p["id"], "ok", "시험")
                time.sleep(0.005)
        t = threading.Thread(target=run, daemon=True)
        return t

    def test_sqld_flows_in_order_one_at_a_time(self):
        from factory import config
        seen = []
        self.sup.start("sqld", "sqld")
        self.approver(seen).start()
        self.sup.join(30)
        self.assertFalse(self.sup.busy, "dry-run 이 끝나야 함")
        ev = self.events()
        kinds = [e["kind"] for e in ev]
        self.assertEqual(kinds[0], "run_start")
        self.assertEqual(kinds[-1], "run_done")
        # 결재: 편성 OK, 검수 OK 에서 멈췄다가 진행
        self.assertEqual(seen, ["편성 OK", "검수 OK"])
        # 창고 결정(SQLD 견본)으로 녹화·집필·요약·책방 외는 들름, 녹화/집필/요약은 건너뜀
        skipped = {e["room"] for e in ev if e["kind"] == "skip"}
        self.assertEqual(skipped, {"record", "writing", "summary"})
        assigned = [e["room"] for e in ev if e["kind"] == "assign"]
        order = [s["room"] for s in config.routes()["routes"]["sqld"]["stations"]]
        self.assertEqual(assigned, [r for r in order if r not in skipped])
        # 한 번에 한 명: work_start ~ work_done 사이에 다른 직원의 work_start 없음
        active = None
        for e in ev:
            if e["kind"] == "work_start":
                self.assertIsNone(active, "동시에 두 명이 일함")
                active = e["worker"]
            elif e["kind"] == "work_done":
                self.assertEqual(active, e["worker"])
                active = None
        # 잠금 짝
        takes = [(e["worker"], e["lock"]) for e in ev if e["kind"] == "lock_take"]
        frees = [(e["worker"], e["lock"]) for e in ev if e["kind"] == "lock_free"]
        self.assertEqual(sorted(takes), sorted(frees))
        self.assertIn(("announcer", "gpu"), takes)
        # 바깥 GPU 사용이면 아나운서실 앞 줄
        self.assertTrue(any(e["kind"] == "walk" and e["to"] == "announcer_queue" for e in ev))
        # 볼 곳 목록(견본)
        self.assertTrue(any(e["kind"] == "check" and e["findings"] for e in ev))

    def test_waits_for_approval_until_clicked(self):
        self.sup.start("sqld", "sqld")
        deadline = time.time() + 10
        while not self.sup.pending() and time.time() < deadline:
            time.sleep(0.01)
        p = self.sup.pending()
        self.assertEqual(len(p), 1)
        self.assertEqual(p[0]["gate"], "편성 OK")
        time.sleep(0.3)  # 결재 없이 기다리는지
        self.assertTrue(self.sup.busy)
        self.assertFalse(any(e["kind"] == "assign" and e["room"] == "announcer" for e in self.events()))
        self.sup.approve(p[0]["id"], "stop")
        self.sup.join(5)
        self.assertEqual(self.events()[-1]["kind"] in ("run_fail", "home"), True)

    def test_one_run_at_a_time(self):
        self.sup.start("sqld", "sqld")
        with self.assertRaises(RuntimeError):
            self.sup.start("com1-27", "written")

    def test_new_course_visits_everything(self):
        seen = []
        self.sup.start("com2p-27", "practical")
        self.approver(seen).start()
        self.sup.join(30)
        ev = self.events()
        self.assertEqual(ev[-1]["kind"], "run_done")
        self.assertFalse([e for e in ev if e["kind"] == "skip"])
        self.assertEqual(seen, ["편성 OK", "녹화 시작", "검수 OK"])


if __name__ == "__main__":
    unittest.main()
