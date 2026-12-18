"""대화 — 대표(사용자) ↔ 공장장. Claude Code CLI 를 헤드리스로 부른다.

- 직원마다 대화 하나(--resume 세션 id 는 state/chat_sessions.json).
- 답이 나오는 중에는 state/chat_live.json 을 계속 덮어써서 사내망 화면도 실시간으로 본다.
- 끝난 말은 사건 기록(kind=chat)에 남는다.
- 오늘은 읽기 도구(Read · Glob · Grep)만 허용, 나머지는 묻지 않고 거절(dontAsk).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

from . import ROOT, config
from .events import EventLog, state_dir

PROMPTS = ROOT / "prompts"
TIMEOUT_S = 600


def _write_json(path: Path, data: dict):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


class Chat:
    def __init__(self, log: EventLog, supervisor=None, claude_bin: str | None = None):
        self.log = log
        self.supervisor = supervisor
        self.claude = claude_bin or shutil.which("claude") or "claude"
        self.dir = state_dir()
        self.sessions_path = self.dir / "chat_sessions.json"
        self.live_path = self.dir / "chat_live.json"
        self._lock = threading.Lock()

    def busy(self) -> bool:
        return self._lock.locked()

    def _sessions(self) -> dict:
        try:
            return json.loads(self.sessions_path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save_session(self, worker: str, sid: str):
        s = self._sessions()
        s[worker] = sid
        _write_json(self.sessions_path, s)

    def send(self, text: str, to: str = "manager") -> bool:
        """대표의 말을 기록하고 뒤에서 답을 받는다. 이미 답하는 중이면 False."""
        if not self._lock.acquire(blocking=False):
            return False
        self.log.emit("chat", who="ceo", to=to, text=text)
        threading.Thread(target=self._reply, args=(text, to), daemon=True, name="chat").start()
        return True

    def _context(self) -> str:
        lines = ["[공장 지금 상황]"]
        sup = self.supervisor
        if sup is not None:
            lines.append(f"- 돌고 있는 과정: {'있음 ' + str(sup.run_id) if sup.busy else '없음'}")
            for p in sup.pending():
                lines.append(f"- 결재 대기: {p['gate']} ({p['worker']} · {p['msg']})")
        try:
            tail = (self.dir / "events.jsonl").read_text(encoding="utf-8").splitlines()[-15:]
            lines.append("- 최근 사건:")
            for t in tail:
                e = json.loads(t)
                if e["kind"] in ("progress", "walk", "arrive", "home"):
                    continue
                lines.append(f"  {e['ts'][11:19]} {e['kind']} {e.get('worker', e.get('who', ''))} {e.get('msg', e.get('text', ''))[:80]}")
        except Exception:
            pass
        return "\n".join(lines)

    def _reply(self, text: str, to: str):
        staff = config.staff_by_id().get(to, {"name": to, "model": "opus"})
        live = {"id": f"{time.time():.3f}", "who": to, "name": staff["name"], "text": "", "done": False}
        _write_json(self.live_path, live)
        prompt_file = PROMPTS / f"{to}.md"
        if not prompt_file.exists():
            prompt_file = PROMPTS / "manager.md"
        args = [self.claude, "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
                "--model", staff.get("model", "opus"),
                "--append-system-prompt-file", str(prompt_file),
                "--allowedTools", "Read", "Glob", "Grep",
                "--permission-mode", "dontAsk",
                "--add-dir", str(ROOT.parent)]
        sid = self._sessions().get(to)
        if sid:
            args += ["--resume", sid]
        full = f"{self._context()}\n\n[대표의 말]\n{text}"
        out_text, err = "", ""
        try:
            proc = subprocess.Popen(args, cwd=str(ROOT), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE)
            proc.stdin.write(full.encode("utf-8"))
            proc.stdin.close()
            start, last_flush = time.time(), 0.0
            for raw in proc.stdout:
                if time.time() - start > TIMEOUT_S:
                    proc.kill()
                    err = "시간 초과"
                    break
                try:
                    m = json.loads(raw.decode("utf-8", "replace"))
                except Exception:
                    continue
                t = m.get("type")
                if t == "system" and m.get("session_id"):
                    self._save_session(to, m["session_id"])
                elif t == "stream_event":
                    d = (m.get("event") or {}).get("delta") or {}
                    if d.get("type") == "text_delta":
                        live["text"] += d.get("text", "")
                        if time.time() - last_flush > 0.15:
                            _write_json(self.live_path, live)
                            last_flush = time.time()
                elif t == "result":
                    out_text = m.get("result") or live["text"]
                    if m.get("session_id"):
                        self._save_session(to, m["session_id"])
                    if m.get("is_error"):
                        err = out_text or "오류"
            proc.wait(timeout=30)
            if not out_text and not err:
                err = (proc.stderr.read() or b"").decode("utf-8", "replace").strip()[-500:] or "답이 비었습니다"
        except FileNotFoundError:
            err = "claude 명령을 찾지 못했습니다(Claude Code 설치 확인)"
        except Exception as e:
            err = repr(e)
        finally:
            final = out_text or live["text"] or f"(답을 받지 못했습니다: {err})"
            self.log.emit("chat", who=to, to="ceo", text=final, error=err or None)
            live.update(text=final, done=True)
            _write_json(self.live_path, live)
            self._lock.release()
