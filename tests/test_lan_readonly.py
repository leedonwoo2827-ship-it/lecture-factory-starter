import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer


class LanReadonlyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        os.environ["FACTORY_STATE"] = cls.tmp.name
        from factory.server import App, make_handler
        cls.app = App("lan", 0)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cls.app))
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.app.tail.stop()
        os.environ.pop("FACTORY_STATE", None)
        cls.tmp.cleanup()

    def url(self, p):
        return f"http://127.0.0.1:{self.port}{p}"

    def test_get_works(self):
        with urllib.request.urlopen(self.url("/api/mode")) as r:
            self.assertTrue(json.load(r)["readonly"])
        with urllib.request.urlopen(self.url("/")) as r:
            self.assertEqual(r.status, 200)
        with urllib.request.urlopen(self.url("/api/docs")) as r:
            self.assertIsInstance(json.load(r), list)

    def test_every_post_is_403(self):
        for p in ("/api/run", "/api/approve", "/api/chat", "/api/stop", "/api/opinion"):
            req = urllib.request.Request(self.url(p), data=b"{}", method="POST", headers={"Content-Type": "application/json"})
            with self.assertRaises(urllib.error.HTTPError) as cm:
                urllib.request.urlopen(req)
            self.assertEqual(cm.exception.code, 403, p)

    def test_no_supervisor_in_lan(self):
        self.assertIsNone(self.app.supervisor)
        self.assertIsNone(self.app.chat)

    def test_static_traversal_blocked(self):
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(self.url("/static/../factory/server.py"))
        self.assertEqual(cm.exception.code, 404)


class LoopbackTest(unittest.TestCase):
    def test_is_loopback(self):
        from factory.server import is_loopback
        self.assertTrue(is_loopback("127.0.0.1"))
        self.assertTrue(is_loopback("::1"))
        self.assertTrue(is_loopback("::ffff:127.0.0.1"))
        self.assertFalse(is_loopback("192.168.50.201"))


if __name__ == "__main__":
    unittest.main()
