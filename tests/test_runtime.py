import json

import pytest

from app.agent.runtime import run_turn
from app.db.store import connect
from app.tools.catalog import Search, build_registry
from app.tools.registry import Tool

SCOPE = ("A", "w1")
QUESTION = "算一下 18×7，再把结果记到待办"
CALC = {"type": "tool_call", "name": "calculator", "arguments": {"expression": "18*7"}}
ADD = {"type": "tool_call", "name": "todo", "arguments": {"action": "add", "text": "126"}}
FINAL = {"type": "final", "answer": "结束"}


@pytest.fixture
def tools(tmp_path):
    db = connect(tmp_path / "test.db")
    yield build_registry(db)
    db.close()


def test_loop(script, tools):
    model = script(CALC, ADD, FINAL)
    turn = run_turn(QUESTION, SCOPE, model, tools)
    assert turn.status == "final" and len(model.requests) == 3
    assert '"value":"126"' in model.requests[1][0][-1]["content"]
    assert '"id":1' in model.requests[2][0][-1]["content"]
    assert len(tools.execute("todo", {"action": "list"}, SCOPE, "x")["data"]) == 1
    assert turn.trace[0]["call_id"] == turn.trace[1]["call_id"]
    direct = run_turn(QUESTION, SCOPE, script(FINAL), tools)
    assert direct.answer == "结束" and not direct.events


def test_limits(script, tools):
    turn = run_turn(QUESTION, SCOPE, script(ADD, ADD, ADD), tools, max_steps=3)
    assert len(turn.events) == 2 and turn.status == "STEP_LIMIT"
    assert len(tools.execute("todo", {"action": "list"}, SCOPE, "x")["data"]) == 2
    assert run_turn("x", SCOPE, script("bad", FINAL), tools).status == "final"
    assert run_turn("x", SCOPE, script("bad", "bad"), tools).status == "INVALID_DECISION"


def test_timeout(script, tools):
    turn = run_turn("private", SCOPE, script(ADD, TimeoutError("private")), tools)
    assert turn.status == "TIMEOUT" and "ID=1" in turn.answer
    tools.execute("todo", ADD["arguments"], SCOPE, turn.events[0]["call_id"])
    assert len(tools.execute("todo", {"action": "list"}, SCOPE, "x")["data"]) == 1
    assert "private" not in json.dumps(turn.trace)


def test_errors(script, tools):
    def fail(*args):
        raise RuntimeError("private")

    tools.register(Tool("broken", "test", Search, fail))
    for name, code in [
        ("private", "UNKNOWN_TOOL"),
        ("todo", "BAD_ARGUMENTS"),
        ("broken", "TOOL_EXCEPTION"),
    ]:
        call = {**CALC, "name": name, "arguments": {"query": "private"}}
        model = script(call, FINAL)
        turn = run_turn("private", SCOPE, model, tools)
        assert code in model.requests[-1][0][-1]["content"]
        assert "private" not in json.dumps(turn.trace)


def test_summary_is_public_only(script, tools):
    model = script({**CALC, "reason_summary": "计算乘积"}, FINAL)
    turn = run_turn("计算", SCOPE, model, tools)
    assert turn.events[0]["purpose"] == "计算乘积"
    assert "计算乘积" not in str(model.requests[1][0])
    assert "计算乘积" not in str(turn.trace)
