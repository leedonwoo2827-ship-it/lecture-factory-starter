"""설정 읽기(표준 라이브러리 tomllib)."""
from __future__ import annotations

import json
import tomllib
from functools import lru_cache

from . import CONFIG


def _toml(name: str) -> dict:
    with open(CONFIG / name, "rb") as f:
        return tomllib.load(f)


@lru_cache(maxsize=None)
def org() -> dict:
    return _toml("org.toml")


@lru_cache(maxsize=None)
def routes() -> dict:
    return _toml("routes.toml")


@lru_cache(maxsize=None)
def commands() -> dict:
    return _toml("commands.toml")["actions"]


@lru_cache(maxsize=None)
def permissions() -> dict:
    return _toml("permissions.toml")


def _ledger() -> dict:
    with open(CONFIG / "courses.json", encoding="utf-8") as f:
        return json.load(f)


def courses() -> list:
    return _ledger()["courses"]


def archive() -> dict:
    return _ledger().get("archive", {})


def extras() -> list:
    return _ledger().get("extras", [])


def staff_by_id() -> dict:
    return {s["id"]: s for s in org()["staff"]}


def room_by_id() -> dict:
    return {r["id"]: r for r in org()["room"]}
