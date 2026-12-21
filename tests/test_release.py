import pytest

from app.agent.parser import parse


@pytest.mark.parametrize(
    "invalid",
    [
        '{"type":"tool_call","name":"x","arguments":{"v":NaN}}',
        r'{"type":"final","answer":"\ud800"}',
    ],
)
def test_strict_json(invalid):
    with pytest.raises(ValueError, match="INVALID_DECISION"):
        parse(invalid)
