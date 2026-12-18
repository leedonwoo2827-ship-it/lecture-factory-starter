"""공장 화면 서버(표준 라이브러리만).

  python -m factory.server --mode local --port 5400   이 PC 전용(127.0.0.1) · 대화·승인·dry-run 버튼
  python -m factory.server --mode lan   --port 5410   사내망 보기 전용(0.0.0.0) · GET 만, 나머지 403

두 서버는 같은 state/events.jsonl 을 꼬리 읽기 하므로 동시에 켜 두면 사내망 화면도 실시간으로 따라온다.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import mimetypes
import socket
import subprocess
import sys
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from . import ROOT, config, layout

mimetypes.add_type("font/ttf", ".ttf")
mimetypes.add_type("text/javascript", ".js")
from .events import EventLog, Tail, state_dir

WEB = ROOT / "web"
DOCS = ROOT / "docs"


def is_loopback(addr: str) -> bool:
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_loopback


def lan_ips() -> list[str]:
    found = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))  # 패킷은 보내지 않음 — 나가는 인터페이스만 고름
        found.append(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    out = []
    for a in found:
        try:
            ip = ipaddress.ip_address(a)
        except ValueError:
            continue
        if ip.is_private and not ip.is_loopback and not ip.is_link_local and a not in out:
            out.append(a)
    return out


def snapshot(events: list[dict]) -> dict:
    """사건을 처음부터 다시 읽어 지금 모습을 만든다(화면 첫 그림 · 시험용)."""
    workers = {s["id"]: {"state": "idle", "room": "yard", "msg": "", "pct": None} for s in config.org()["staff"]}
    pending, run, findings, inventory, locks = {}, None, [], None, {}
    for e in events:
        k, w = e["kind"], e.get("worker")
        if k == "run_start":
            run = {"id": e["run"], "course": e["course"], "route": e["route"], "name": e.get("route_name"), "status": "도는 중"}
            findings = []
        elif k in ("run_done", "run_fail") and run and run["id"] == e.get("run"):
            run["status"] = "끝" if k == "run_done" else f"멈춤 · {e.get('msg', '')}"
        if w in workers:
            ws = workers[w]
            if k == "walk":
                ws.update(state="walking", to=e["to"])
            elif k == "arrive":
                ws.update(state="arrived", room=e["room"])
            elif k in ("work_start", "progress"):
                ws.update(state="working", room=e["room"], msg=e.get("msg", ""), pct=e.get("pct"))
            elif k == "lock_wait":
                ws.update(state="waiting_lock", msg=e.get("msg", ""))
            elif k == "approval_request":
                ws.update(state="waiting_approval", msg=e.get("msg", ""))
            elif k == "home":
                ws.update(state="idle", room="yard", msg="", pct=None)
        if k == "approval_request":
            pending[e["id"]] = {x: e.get(x) for x in ("id", "gate", "worker", "room", "msg", "run")}
        elif k == "approval":
            pending.pop(e.get("id"), None)
        elif k == "check":
            for f in e.get("findings", []):
                findings.append({**f, "room": e.get("room"), "run": e.get("run")})
        elif k == "inventory":
            inventory = e
        elif k == "lock_take":
            locks[e["lock"]] = w
        elif k == "lock_free":
            locks.pop(e["lock"], None)
    if run and run["status"] != "도는 중":
        pending = {}
    return {"workers": workers, "pending": list(pending.values()), "run": run, "findings": findings,
            "inventory": inventory, "locks": locks}


class App:
    def __init__(self, mode: str, port: int, speed: float = 1.0):
        self.mode, self.port = mode, port
        self.readonly = mode != "local"
        self.tail = Tail()
        self.live_path = state_dir() / "chat_live.json"
        self.supervisor = self.chat = None
        if not self.readonly:
            from .chat import Chat
            from .supervisor import Supervisor
            self.log = EventLog()
            self.supervisor = Supervisor(self.log, speed=speed)
            self.chat = Chat(self.log, self.supervisor)
            self.log.emit("note", msg=f"공장 문 열림 — {mode} :{port}", quiet=True)
            # 지난번 창을 닫을 때 돌던 dry-run 이 있으면 「끊김」으로 닫는다(안 그러면 시작 단추가 계속 잠김)
            self.tail.read_new()
            run = snapshot(self.tail.since(0)).get("run")
            if run and run.get("status") == "도는 중":
                self.log.emit("run_fail", run=run.get("id"), msg="서버가 다시 켜짐 — 지난 dry-run 끊김", stale=True)
        self.tail.start()

    def live(self) -> dict | None:
        try:
            return json.loads(self.live_path.read_text(encoding="utf-8"))
        except Exception:
            return None


def make_handler(app: App):
    class H(BaseHTTPRequestHandler):
        server_version = "LectureFactory/1"
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # 조용히
            pass

        # ---------- 공통 ----------
        def _send(self, status, body: bytes, ctype="application/json; charset=utf-8", extra=None):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, obj, status=200):
            self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

        def _deny(self, why="보기 전용입니다"):
            self._json({"ok": False, "error": why}, HTTPStatus.FORBIDDEN)

        # ---------- GET ----------
        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            p = unquote(u.path)
            if p in ("/", "/index.html"):
                return self._file(WEB / "index.html")
            if p.startswith("/static/"):
                return self._file(WEB / p[len("/static/"):], base=WEB)
            if p == "/api/mode":
                return self._json({"mode": app.mode, "readonly": app.readonly, "port": app.port,
                                   "lan": [f"http://{ip}:{app.port}" for ip in lan_ips()] if app.readonly else []})
            if p == "/api/config":
                org = config.org()
                return self._json({"org": org, "routes": {k: {"name": v["name"], "note": v.get("note", ""),
                                                              "stations": [s["room"] for s in v["stations"]]}
                                                          for k, v in config.routes()["routes"].items()},
                                   "courses": config.courses(), "extras": config.extras(), "archive": config.archive(), "ok_note": config._ledger().get("ok_note", ""),
                                   "layout": layout.scene()})
            if p == "/api/events":
                since = int(q.get("since", ["0"])[0])
                return self._json(app.tail.since(since))
            if p == "/api/state":
                return self._json(snapshot(app.tail.since(0)))
            if p == "/api/live":
                return self._json(app.live())
            if p == "/api/docs":
                return self._json(self._doc_list())
            if p.startswith("/api/doc/"):
                return self._doc(p[len("/api/doc/"):])
            if p == "/stream":
                return self._stream(int(q.get("since", ["0"])[0]))
            self._json({"ok": False, "error": "없는 주소"}, HTTPStatus.NOT_FOUND)

        def _file(self, path: Path, base: Path = WEB):
            try:
                path = path.resolve()
                path.relative_to(base.resolve())
            except (ValueError, OSError):
                return self._json({"error": "없는 파일"}, HTTPStatus.NOT_FOUND)
            if not path.is_file():
                return self._json({"error": "없는 파일"}, HTTPStatus.NOT_FOUND)
            ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
                ctype += "; charset=utf-8"
            self._send(200, path.read_bytes(), ctype)

        def _doc_list(self):
            out = []
            for f in sorted(DOCS.rglob("*.md")):
                rel = f.relative_to(DOCS).as_posix()[:-3]
                out.append({"name": rel, "title": f.stem})
            return out

        def _doc(self, name: str):
            names = {d["name"] for d in self._doc_list()}
            if name not in names:
                return self._json({"error": "없는 문서"}, HTTPStatus.NOT_FOUND)
            self._send(200, (DOCS / f"{name}.md").read_bytes(), "text/markdown; charset=utf-8")

        def _stream(self, since: int):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.end_headers()
            self.close_connection = True
            last_live = None
            last_beat = time.time()
            try:
                while True:
                    evs = app.tail.wait(since, timeout=0.3)
                    for e in evs:
                        self.wfile.write(f"id: {e['seq']}\nevent: ev\ndata: {json.dumps(e, ensure_ascii=False)}\n\n".encode("utf-8"))
                        since = e["seq"]
                    live = app.live()
                    if live and live != last_live:
                        self.wfile.write(f"event: live\ndata: {json.dumps(live, ensure_ascii=False)}\n\n".encode("utf-8"))
                        last_live = live
                    if time.time() - last_beat > 15:
                        self.wfile.write(b": beat\n\n")
                        last_beat = time.time()
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                return

        # ---------- POST (이 PC 전용) ----------
        def do_POST(self):
            if app.readonly:
                return self._deny()
            if not is_loopback(self.client_address[0]):
                return self._deny("이 PC 에서만")
            host = (self.headers.get("Host") or "").split(":")[0]
            if host not in ("127.0.0.1", "localhost"):
                return self._deny("주소가 다릅니다")
            if "application/json" not in (self.headers.get("Content-Type") or ""):
                return self._deny("JSON 만")
            try:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(n) or b"{}")
            except Exception:
                return self._json({"ok": False, "error": "본문을 읽지 못함"}, 400)
            p = urlparse(self.path).path
            sup, chat = app.supervisor, app.chat
            try:
                if p == "/api/run":
                    rid = sup.start(body.get("course", "sqld"), body.get("route", "sqld"), dry_run=True)
                    return self._json({"ok": True, "run": rid})
                if p == "/api/stop":
                    sup.stop()
                    return self._json({"ok": True})
                if p == "/api/approve":
                    ok = sup.approve(body["id"], body.get("decision", "ok"), "대표")
                    return self._json({"ok": ok})
                if p == "/api/chat":
                    text = (body.get("text") or "").strip()
                    if not text:
                        return self._json({"ok": False, "error": "빈 말"}, 400)
                    ok = chat.send(text, body.get("to", "manager"))
                    return self._json({"ok": ok, "error": None if ok else "아직 답하는 중"})
            except (RuntimeError, ValueError, NotImplementedError, KeyError) as e:
                return self._json({"ok": False, "error": str(e)}, 409)
            self._json({"ok": False, "error": "없는 주소"}, HTTPStatus.NOT_FOUND)

        def do_PUT(self):
            self._deny()

        do_DELETE = do_PATCH = do_PUT

    return H


BIG = {
    "0": ["###", "# #", "# #", "# #", "###"], "1": [" # ", "## ", " # ", " # ", "###"],
    "2": ["###", "  #", "###", "#  ", "###"], "3": ["###", "  #", "###", "  #", "###"],
    "4": ["# #", "# #", "###", "  #", "  #"], "5": ["###", "#  ", "###", "  #", "###"],
    "6": ["###", "#  ", "###", "# #", "###"], "7": ["###", "  #", "  #", "  #", "  #"],
    "8": ["###", "# #", "###", "# #", "###"], "9": ["###", "# #", "###", "  #", "###"],
    ".": ["   ", "   ", "   ", "   ", " # "], ":": ["   ", " # ", "   ", " # ", "   "],
}


def big(text: str) -> str:
    rows = ["", "", "", "", ""]
    for ch in text:
        g = BIG.get(ch, ["   "] * 5)
        for i in range(5):
            rows[i] += g[i].replace("#", "█") + " "
    return "\n".join(rows)


def firewall_ok(port: int) -> bool | None:
    try:
        r = subprocess.run(["netsh", "advfirewall", "firewall", "show", "rule", f"name=LectureFactory-LAN-{port}"],
                           capture_output=True, timeout=10)
        return r.returncode == 0
    except Exception:
        return None


def main(argv=None):
    sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description="강의 공장 화면 서버")
    ap.add_argument("--mode", choices=["local", "lan"], default="local")
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--speed", type=float, default=1.0, help="dry-run 속도 배율")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    port = a.port or (5400 if a.mode == "local" else 5410)
    host = "127.0.0.1" if a.mode == "local" else "0.0.0.0"
    app = App(a.mode, port, a.speed)
    try:
        srv = ThreadingHTTPServer((host, port), make_handler(app))
    except OSError:
        print(f"\n  [이미 켜져 있음] {port} 번이 쓰이는 중입니다 — 다른 창에서 이미 켠 것 같아요.")
        if a.mode == "local" and not a.no_browser:
            webbrowser.open(f"http://127.0.0.1:{port}")
            print("  브라우저만 다시 열었습니다.")
        return 1
    srv.daemon_threads = True
    if a.mode == "local":
        url = f"http://127.0.0.1:{port}"
        print(f"\n  강의 공장(이 PC 전용) : {url}\n  끄려면 이 창에서 Ctrl+C\n")
        if not a.no_browser:
            threading.Timer(0.8, webbrowser.open, args=(url,)).start()
    else:
        ips = lan_ips()
        print("\n  강의 공장 — 사내망 보기 전용(승인·실행·파일 열기 불가)\n")
        for ip in ips or ["(사내망 주소를 찾지 못함)"]:
            print(f"  http://{ip}:{port}\n")
            if ips:
                print(big(f"{ip}:{port}") + "\n")
        fw = firewall_ok(port)
        if fw is False:
            print("  [방화벽] 다른 PC 에서 안 열리면, 관리자 PowerShell 에서 한 번만:")
            print(f"    netsh advfirewall firewall add rule name=LectureFactory-LAN-{port} dir=in action=allow "
                  f"protocol=TCP localport={port} profile=private\n")
        print("  끄려면 이 창에서 Ctrl+C\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        if app.supervisor:
            app.supervisor.stop()


if __name__ == "__main__":
    sys.exit(main())
