import pytest

from app.db.store import connect
from app.tools.catalog import Search, build_registry
from app.tools.registry import Tool

A = ("A", "w1")


@pytest.fixture
def run(tmp_path):
    db = connect(tmp_path / "test.db")
    yield build_registry(db).execute
    db.close()


def test_registry():
    reg = build_registry(None)
    tool = Tool("extra", "临时工具", Search, lambda args, *_: args.query)
    reg.register(tool)
    assert reg.list_schemas()[-1]["parameters"]["required"] == ["query"]
    with pytest.raises(ValueError):
        reg.register(tool)
    assert reg.execute("extra", {"query": "q"}, A, "1")["data"] == "q"


def test_calc(run):
    for expr, value in [("(2+3)*4", "20"), ("0.1+0.2", "0.3"), ("-2/4", "-0.5")]:
        assert run("calculator", {"expression": expr}, A, "1")["data"]["value"] == value
    for expr in ["1/0", "exec()", "2**32", "1+" * 20 + "1", "9" * 50]:
        assert not run("calculator", {"expression": expr}, A, "1")["ok"]


def test_mcp_arguments(run):
    for name, args in [("search", {"query": " "}), ("weather", {"city": "杭州", "day": "上月"})]:
        assert run(name, args, A, "1")["error_code"] == "BAD_ARGUMENTS"


def test_isolation(run):
    add = {"action": "add", "text": "126"}
    first = run("todo", add, A, "1")
    assert run("todo", add, A, "1") == first
    assert run("todo", add, A, "2") != first
    assert len(run("todo", {"action": "list"}, A, "3")["data"]) == 2
    done = {"action": "done", "id": first["data"]["id"]}
    for scope in [("A", "w2"), ("B", "w1")]:
        assert not run("todo", done, scope, "4")["ok"]
        assert run("todo", {"action": "list"}, scope, "5")["data"] == []
    assert run("todo", done, A, "6")["ok"]
    for args in [{}, {"action": "add"}, {**add, "session_id": "w2"}]:
        assert run("todo", args, A, "7")["error_code"] == "BAD_ARGUMENTS"
    assert run("missing", {}, A, "8")["error_code"] == "UNKNOWN_TOOL"
