from contextlib import closing

import pytest

from app.agent.runtime import event_messages
from app.db.store import connect
from app.services.memory_service import MemoryService
from app.services.session_service import SessionService


def test_summary(script, tmp_path):
    with closing(connect(tmp_path / "m.db")) as db:
        service = SessionService(db, ("a", "w1"))
        memory = service.memory = MemoryService(
            db, service.scope, rounds=2, budget=360, summary_limit=120
        )
        for text in ["周报只写两句", *[f"记录{i}" for i in range(12)]]:
            service.chat(text, script({"type": "final", "answer": "收到"}))
        history = memory.load_context()
        assert history == memory.load_context()
        assert "周报只写两句" in history[0]["content"]
        assert history[-2]["content"] == "记录11"
        assert sum(len(m["content"]) for m in history) <= 360
        assert len(history) == 5
        assert SessionService(db, ("a", "w2")).memory.load_context() == []
        assert len(service.history()) == 13
        with pytest.raises(ValueError, match="4000"):
            service.chat("x" * 4001, script())


def test_cut():
    events = [
        {
            "call_id": "c",
            "call": {"name": "x"},
            "result": {"ok": True, "data": {"id": 7, "value": 126, "text": "a" * 5000}},
        }
    ]
    pair = list(event_messages(events))
    assert len(pair) == 2
    text = pair[-1]["content"]
    assert "truncated" in text and "126" in text and len(text) < 1800
