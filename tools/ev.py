"""대화창(Claude Code)에서 한 일을 공장 화면에 올린다 — state/events.jsonl 에 한 줄.
쓰기: python tools/ev.py <kind> key=value ...   예) python tools/ev.py progress worker=editor room=editing msg="L01 렌더" pct=40
pct 처럼 숫자면 숫자로 넣는다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory.events import EventLog  # noqa: E402


def main() -> None:
    kind, kv = sys.argv[1], {}
    for a in sys.argv[2:]:
        k, _, v = a.partition("=")
        kv[k] = int(v) if v.lstrip("-").isdigit() else v
    print(EventLog().emit(kind, **kv))


if __name__ == "__main__":
    main()
