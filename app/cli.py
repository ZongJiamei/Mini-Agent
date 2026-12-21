import argparse
import sys
from contextlib import closing
from pathlib import Path

import httpx

from app.agent.live import Live
from app.agent.runtime import encode
from app.core.settings import LOCAL_ENV, Settings
from app.db.store import connect
from app.services.session_service import SessionService


def interact(args, service, settings, model):
    print("输入 /history 查看记录，/sessions 列出会话，/exit 退出")
    while True:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            return
        if text == "/exit":
            return
        if text == "/sessions":
            print(service.sessions())
            continue
        if text == "/history":
            for row in service.history():
                print(row["question"], "→", row["answer"])
            continue
        if not text:
            continue
        try:
            turn = service.chat(text, model, settings.max_steps)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            continue
        if args.trace:
            for event in turn.trace:
                print(encode(event), file=sys.stderr)
        print(turn.answer)


def main():
    parser = argparse.ArgumentParser(description="Mini-Agent")
    parser.add_argument("--user", required=True)
    parser.add_argument("--session", required=True)
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--db", type=Path, default=Path("data/agent.sqlite3"))
    args = parser.parse_args()
    if not args.user.strip() or not args.session.strip():
        parser.error("用户和会话不能为空")
    try:
        settings = Settings.load("live", local_path=LOCAL_ENV)
        args.db.parent.mkdir(parents=True, exist_ok=True)
        with closing(connect(args.db)) as db:
            service = SessionService(db, (args.user, args.session))
            with httpx.Client() as client:
                interact(args, service, settings, Live(settings, client))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
