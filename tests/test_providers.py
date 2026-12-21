import httpx
import pytest

from app.tools.providers import condition, forecast, search_web


def test_conditions():
    assert condition(0) == "晴"
    assert condition(65) == "大雨"
    assert "101" in condition(101)


def test_fail_closed():
    def down(request):
        return httpx.Response(503)

    with httpx.Client(transport=httpx.MockTransport(down)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            search_web("SQLite", client)
        with pytest.raises(httpx.HTTPStatusError):
            forecast("杭州", "今天", client)
