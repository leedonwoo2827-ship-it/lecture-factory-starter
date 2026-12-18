"""자원 잠금 — 화면·GPU·렌더는 한 번에 한 사람. 디스크 여유가 모자라면 들어가지 않는다.

GPU 는 공장 밖 프로그램(다른 앱이 띄운 OmniVoice·렌더)도 쓰므로 nvidia-smi 로 바깥 사용도 본다.
"""
from __future__ import annotations

import shutil
import re
import subprocess
import threading

from . import config


class LockBoard:
    def __init__(self):
        res = config.org().get("resources", {})
        self.names = list(res.get("locks", ["screen", "gpu", "render"]))
        self.disk_drive = res.get("disk_drive", "D:/")
        self.disk_min_gb = float(res.get("disk_min_gb", 20))
        self._held: dict[str, str] = {}
        self._cv = threading.Condition()

    def holder(self, name: str) -> str | None:
        return self._held.get(name)

    def snapshot(self) -> dict:
        return dict(self._held)

    def try_take(self, names: list[str], who: str) -> bool:
        with self._cv:
            if any(self._held.get(n) not in (None, who) for n in names):
                return False
            for n in names:
                self._held[n] = who
            return True

    def take(self, names: list[str], who: str, timeout: float | None = None) -> bool:
        with self._cv:
            ok = self._cv.wait_for(lambda: all(self._held.get(n) in (None, who) for n in names), timeout)
            if not ok:
                return False
            for n in names:
                self._held[n] = who
            return True

    def free(self, names: list[str], who: str):
        with self._cv:
            for n in names:
                if self._held.get(n) == who:
                    del self._held[n]
            self._cv.notify_all()

    def disk_free_gb(self) -> float | None:
        try:
            return shutil.disk_usage(self.disk_drive).free / 1e9
        except OSError:
            return None


def external_gpu_users() -> list[str]:
    """공장 밖에서 GPU 를 쓰는 프로그램 이름(없거나 확인 불가면 빈 목록)."""
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=process_name", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=5,
        ).stdout
    except Exception:
        return []
    names = []
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        name = line.replace("\\", "/").rsplit("/", 1)[-1]
        # Windows 는 화면 그리는 앱(Code.exe 등)도 목록에 나온다 → 무거운 계산 프로그램만 센다
        if HEAVY.search(name) and name not in names:
            names.append(name)
    return names


HEAVY = re.compile(r"python|ffmpeg|ollama|whisper|omnivoice|comfy|torch|llama|tts|blender|obs", re.I)
