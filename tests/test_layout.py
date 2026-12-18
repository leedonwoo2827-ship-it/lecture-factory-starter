"""나선형 고리 배치 — 실이 늘어도 자리가 생기고, 모든 실에 마당에서 걸어갈 수 있어야 한다."""
import unittest

from factory import layout as L


class LayoutTest(unittest.TestCase):
    def test_capacity_per_ring(self):
        self.assertEqual([L.ring_capacity(k) for k in (1, 2, 3, 4)], [13, 21, 29, 37])

    def test_current_org(self):
        s = L.build()
        ids = [r["id"] for r in s["rooms"] if not r.get("empty")]
        self.assertEqual(len([r for r in s["rooms"] if r["ring"] == 1]), 13)
        self.assertEqual(ids[0], "desk")
        self.assertEqual(ids[12], "ceo")
        for rid in ("shorts", "game", "newteam"):
            self.assertEqual(next(r for r in s["rooms"] if r["id"] == rid)["ring"], 2)
        self.assertTrue(s["rooms"][-1].get("empty"))      # 다음 자리 미리보기

    def test_every_room_reachable_from_yard(self):
        s = L.build()
        for r in s["rooms"]:
            if r.get("empty"):
                continue
            sx, sy = r["work_spot"][:2]
            self.assertIsNotNone(L.path(s, (10, 9), (int(sx), int(sy))), r["id"])
            for q in r.get("queue", []):
                self.assertIsNotNone(L.path(s, (10, 9), tuple(q)), (r["id"], q))
        for h in s["homes"]:
            self.assertIsNotNone(L.path(s, (10, 9), (int(h[0]), int(h[1]))), h)

    def test_rooms_only_through_doors(self):
        s = L.build()
        r = next(r for r in s["rooms"] if r["id"] == "planning")
        rx, ry, rw, rh = r["rect"]
        doors = {tuple(t) for t in r["door_tiles"]}
        # 문이 아닌 안쪽 변 칸 → 바깥 칸으로는 못 나감
        for y in range(ry, ry + rh):
            t = (rx + rw - 1, y)
            if t not in doors:
                self.assertFalse(L.can_step(s, t, (t[0] + 1, t[1])))

    def test_spiral_grows_outward(self):
        many = [{"id": f"t{i}", "name": f"편집{i}실", "label": f"편집{i}실", "zone": "본공장", "kind": "편집"}
                for i in range(13 + 21 + 5)]
        s = L.build(many, preview=1)
        self.assertEqual(max(r["ring"] for r in s["rooms"]), 3)
        self.assertEqual(len({tuple(r["rect"]) for r in s["rooms"]}), len(s["rooms"]))   # 겹치는 자리 없음
        last = [r for r in s["rooms"] if not r.get("empty")][-1]
        self.assertIsNotNone(L.path(s, (10, 9), (int(last["work_spot"][0]), int(last["work_spot"][1]))))


if __name__ == "__main__":
    unittest.main()
