import pytest

from app.agent.parser import parse
from app.agent.prompt_loader import load_prompt


def test_decisions(script):
    model = script(
        {"type": "final", "answer": "ok"},
        {"type": "tool_call", "name": "todo", "arguments": {}, "reason_summary": "查询"},
    )
    history = []
    assert parse(model.decide(history, [])).answer == "ok"
    history.append({})
    assert parse(model.decide(history, [])).reason_summary == "查询"
    assert model.requests[0][0] == []


@pytest.mark.parametrize(
    "bad",
    [
        "?",
        "{}",
        '{"type":"final","answer":" "}',
        '{"type":"other"}',
        '{"type":"final","answer":"ok","name":"x"}',
        '{"type":"tool_call","name":"x","arguments":[]}',
        '{"type":"final","answer":"a","answer":"b"}',
    ],
)
def test_invalid(bad):
    with pytest.raises(ValueError, match="INVALID_DECISION"):
        parse(bad)


def test_template(tmp_path):
    assert load_prompt()[0].startswith("v")
    for v in ["../bad", "v999"]:
        (tmp_path / "active.json").write_text('{"scene":"runtime","version":"' + v + '"}')
        with pytest.raises(ValueError):
            load_prompt(tmp_path)
