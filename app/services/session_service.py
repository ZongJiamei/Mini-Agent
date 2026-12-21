import json
from dataclasses import asdict

from app.agent.runtime import encode, run_turn
from app.db.store import Scope
from app.tools.catalog import build_registry
from app.services.memory_service import MemoryService


class SessionService:
    def __init__(self, db, scope: Scope):
        self.db = db
        self.scope = scope
        self.tools = build_registry(db)
        self.memory = MemoryService(db, scope)
        db.executescript("""
            CREATE TABLE IF NOT EXISTS sessions(
                user TEXT, session TEXT, PRIMARY KEY(user,session)
            );
            CREATE TABLE IF NOT EXISTS turns(
                seq INTEGER PRIMARY KEY, user TEXT, session TEXT,
                run_id TEXT UNIQUE, body TEXT
            );
            CREATE INDEX IF NOT EXISTS conversation ON turns(user,session,seq);
        """)
        with db:
            db.execute("INSERT OR IGNORE INTO sessions VALUES(?,?)", scope)

    def sessions(self):
        return [
            r[0]
            for r in self.db.execute(
                "SELECT session FROM sessions WHERE user=? ORDER BY session", (self.scope[0],)
            )
        ]

    def history(self):
        return [
            json.loads(r[0])
            for r in self.db.execute(
                "SELECT body FROM turns WHERE user=? AND session=? ORDER BY seq", self.scope
            )
        ]

    def count(self):
        return self.db.execute(
            "SELECT count(*) FROM turns WHERE user=? AND session=?", self.scope
        ).fetchone()[0]

    def chat(self, question, model, max_steps=6):
        if len(question) > 4000:
            raise ValueError("输入超过 4000 字符，请缩短后重试")
        context = self.memory.load_context()
        turn = run_turn(question, self.scope, model, self.tools, context, max_steps)
        body = asdict(turn)
        body.pop("trace")
        with self.db:
            self.db.execute(
                "INSERT INTO turns(user,session,run_id,body) VALUES(?,?,?,?)",
                (*self.scope, turn.run_id, encode(body)),
            )
        return turn
