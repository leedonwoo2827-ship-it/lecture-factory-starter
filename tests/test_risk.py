import unittest

from factory.risk import judge, split_command


class RiskTest(unittest.TestCase):
    def test_split_keeps_quotes(self):
        self.assertEqual(split_command('echo "a && b" && ls'), ['echo "a && b"', "ls"])
        self.assertEqual(split_command("a | b; c || d\ne"), ["a", "b", "c", "d", "e"])

    def test_chained_takes_max(self):
        v = judge("run.bat make --job sqld && del x", "lead")
        self.assertEqual(v.level, 5)
        self.assertEqual(v.decision, "ceo")

    def test_read_is_auto(self):
        self.assertEqual(judge("ffprobe a.mp4 | grep Duration", "worker").decision, "auto")

    def test_production_needs_manager_for_worker(self):
        self.assertEqual(judge("run.bat make --job sqld --only L01", "worker").decision, "manager")
        self.assertEqual(judge("run.bat make --job sqld --only L01", "lead").decision, "auto")

    def test_dry_run_is_low(self):
        self.assertEqual(judge("stage.bat sqld all --dry-run", "worker").level, 2)
        self.assertEqual(judge("stage.bat sqld all", "worker").decision, "ceo")

    def test_record_needs_ceo(self):
        self.assertEqual(judge("run.bat record --job com2p-27", "manager").decision, "ceo")

    def test_ipgip_forbidden(self):
        self.assertEqual(judge("run.bat make --job ipgip", "manager").decision, "forbid")
        self.assertEqual(judge("type C:/work/app1/jobs/ipgip/state.json", "manager").decision, "forbid")

    def test_commit_and_deploy_go_to_ceo(self):
        self.assertEqual(judge("git commit -m x", "manager").decision, "ceo")
        self.assertEqual(judge("deploy.bat", "manager").decision, "ceo")

    def test_unknown_defaults_to_3(self):
        self.assertEqual(judge("foo --bar", "worker").level, 3)


if __name__ == "__main__":
    unittest.main()
