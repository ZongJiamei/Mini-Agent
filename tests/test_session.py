from contextlib import closing

from app.db.store import connect
from app.services.session_service import SessionService


def test_windows(tmp_path, script):
    path = tmp_path / "shared.db"
    final = {"type": "final", "answer": "已记录"}

    def add(text):
        return {"type": "tool_call", "name": "todo", "arguments": {"action": "add", "text": text}}

    with closing(connect(path)) as db1, closing(connect(path)) as db2:
        a = SessionService(db1, ("A", "w1"))
        b = SessionService(db2, ("A", "w2"))
        c = SessionService(db2, ("B", "w1"))
        a.chat("杭州", script(add("出门带伞"), final))
        b.chat("登录和单测", script(add("发周报"), final))
        assert c.history() == [] and c.sessions() == ["w1"]
        assert a.sessions() == ["w1", "w2"]
        assert "杭州" not in str(b.history())
    with closing(connect(path)) as db:
        resumed = SessionService(db, ("A", "w1"))
        model = script(
            {"type": "tool_call", "name": "todo", "arguments": {"action": "list"}}, final
        )
        answer = resumed.chat("新的追问", model)
        history = str(model.requests[0][0])
        assert "出门带伞" in history and "发周报" not in history
        assert history.count("新的追问") == 1
        assert [t["text"] for t in answer.events[0]["result"]["data"]] == ["出门带伞"]
