"""本地单用户网页入口。运行 python -m app.web。"""

import argparse
import json
import re
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from uuid import uuid4

import httpx

from app.agent.live import Live
from app.core.settings import LOCAL_ENV, Settings
from app.db.store import connect
from app.services.session_service import SessionService


STATIC = Path(__file__).resolve().parents[1] / "web"
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/mark.svg": ("mark.svg", "image/svg+xml"),
}
USER = "web"


class Workspace:
    def __init__(self, path, settings):
        self.path = path
        self.settings = settings
        self.lock = Lock()
        self.active = set()
        with closing(connect(path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS web_titles(
                       session TEXT PRIMARY KEY, title TEXT, updated TEXT)""")

    def dispatch(self, data):
        if not isinstance(data, dict):
            raise ValueError("请求格式错误")
        action, sid = data.get("action"), data.get("session", "")
        if action == "list":
            with closing(connect(self.path)) as db:
                rows = db.execute(
                    "SELECT session,title FROM web_titles ORDER BY updated DESC, rowid DESC"
                )
                return {
                    "sessions": [dict(r) for r in rows],
                    "model": self.settings.name if self.settings else None,
                }
        if not isinstance(sid, str) or not re.fullmatch("[a-f0-9]{32}", sid):
            raise ValueError("会话编号无效")
        if action not in ("view", "rename", "send", "done"):
            raise ValueError("不支持此操作")
        if action == "view":
            return self.handle(sid, action, data)
        with self.lock:
            if sid in self.active:
                raise ValueError("这个会话正在处理另一条请求，请稍后刷新")
            self.active.add(sid)
        try:
            return self.handle(sid, action, data)
        finally:
            with self.lock:
                self.active.discard(sid)

    def handle(self, sid, action, data):
        with closing(connect(self.path)) as db:
            row = db.execute("SELECT title FROM web_titles WHERE session=?", (sid,)).fetchone()
            if not row and action != "send":
                raise ValueError("未找到会话")
            service = SessionService(db, (USER, sid))
            text = data.get("text", "")
            if action in ("send", "rename"):
                limit = 4000 if action == "send" else 48
                if not isinstance(text, str) or not 0 < len(text.strip()) <= limit:
                    raise ValueError(f"请输入 1 到 {limit} 个字符")
                text = text.strip()
            if action == "send":
                if not self.settings:
                    raise ValueError("请先配置 .env.local 并重启服务")
                with db:
                    db.execute(
                        """INSERT INTO web_titles VALUES(?,?,strftime('%Y-%m-%d %H:%M:%f','now'))
                               ON CONFLICT(session) DO UPDATE SET updated=excluded.updated""",
                        (sid, text.splitlines()[0][:32]),
                    )
                with httpx.Client() as client:
                    service.chat(text, Live(self.settings, client), self.settings.max_steps)
            if action == "rename":
                with db:
                    db.execute("UPDATE web_titles SET title=? WHERE session=?", (text, sid))
            if action == "done":
                receipt = service.tools.execute(
                    "todo", {"action": "done", "id": data.get("id")}, service.scope, uuid4().hex
                )
                if not receipt["ok"]:
                    raise ValueError("无法完成该待办，请刷新后重试")
            todos = service.tools.execute("todo", {"action": "list"}, service.scope, uuid4().hex)
            if not todos["ok"]:
                raise ValueError("读取待办失败")
            title = db.execute("SELECT title FROM web_titles WHERE session=?", (sid,)).fetchone()[0]
            return {"title": title, "turns": service.history(), "todos": todos["data"]}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def valid_origin(self):
        port = self.server.server_port
        host = self.headers.get("Host", "")
        return host in (f"127.0.0.1:{port}", f"localhost:{port}") and self.headers.get(
            "Origin"
        ) in (None, "http://" + host)

    def send_data(self, code, content, mime="application/json"):
        if not isinstance(content, bytes):
            content = json.dumps(content).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; "
            "object-src 'none'; base-uri 'none'; form-action 'none'; style-src 'self' 'unsafe-inline'",
        )
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        path = self.path.partition("?")[0]
        if not self.valid_origin() or path not in ASSETS:
            return self.send_data(404, {"error": "未找到"})
        name, mime = ASSETS[path]
        self.send_data(200, (STATIC / name).read_bytes(), mime)

    def do_POST(self):
        if (
            not self.valid_origin()
            or self.path != "/api"
            or self.headers.get_content_type() != "application/json"
            or self.headers.get("X-Mini-Agent") != "web"
        ):
            return self.send_data(403, {"error": "请求来源无效"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 32768:
                return self.send_data(413, {"error": "请求体大小不正确"})
            data = json.loads(self.rfile.read(length))
            result = self.server.workspace.dispatch(data)
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            return self.send_data(400, {"error": "请求格式有误"})
        except ValueError as exc:
            return self.send_data(400, {"error": str(exc)})
        except sqlite3.Error:
            return self.send_data(503, {"error": "数据库暂不可用"})
        except Exception:
            return self.send_data(500, {"error": "服务处理失败，请刷新后核对待办"})
        self.send_data(200, result)


def create_server(db_path, settings, port=8765):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    workspace = Workspace(db_path, settings)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.workspace = workspace
    return server


def main():
    parser = argparse.ArgumentParser(description="Mini-Agent 网页版")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--db", type=Path, default=Path("data/agent.sqlite3"))
    args = parser.parse_args()
    try:
        settings = Settings.load("live", local_path=LOCAL_ENV)
    except ValueError:
        settings = None
        print("未找到有效模型配置，可浏览历史记录。请检查 .env.local 并重启。")
    with create_server(args.db, settings, args.port) as server:
        print(f"http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
