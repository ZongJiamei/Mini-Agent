import json

import httpx
import pytest

from app.agent.live import Live
from app.agent.runtime import run_turn
from app.core.settings import Settings
from app.tools.catalog import Search, build_registry
from app.tools.registry import Tool

SETTINGS = Settings(6, "test-model", "https://example.invalid/v1", "TEST_ONLY_MARKER")
SCOPE = ("a", "w1")


def test_dynamic_http():
    reg = build_registry(None)
    requests = []

    def handler(request):
        assert request.url.path == "/v1/chat/completions"
        payload = json.loads(request.content)
        requests.append(payload)
        raw = json.dumps({"type": "final", "answer": "ok"})
        return httpx.Response(200, json={"choices": [{"message": {"content": raw}}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        model = Live(SETTINGS, client)
        for i in range(2):
            turn = run_turn("q", SCOPE, model, reg)
            assert turn.status == "final"
            system = requests[-1]["messages"][0]["content"]
            assert json.loads(system.split("本轮可用工具 JSON Schema：")[1]) == reg.list_schemas()
            if not i:
                reg.register(Tool("extra", "临时", Search, lambda *_: 1))
    assert len(requests) == 2


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (403, "AUTH_ERROR"),
        (429, "RATE_LIMIT"),
        (500, "HTTP_ERROR"),
        (200, "BAD_RESPONSE"),
        (0, "TIMEOUT"),
    ],
)
def test_http_error(status, code):
    def respond(req):
        if not status:
            raise httpx.ReadTimeout(SETTINGS.key)
        return httpx.Response(status, text=SETTINGS.key)

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        turn = run_turn("private", SCOPE, Live(SETTINGS, client), build_registry(None))
    assert turn.status == code
    assert SETTINGS.key not in str(turn.trace) + turn.answer
    assert "private" not in str(turn.trace)


def test_rollback(tmp_path, script):
    def switch(v):
        (tmp_path / "active.json").write_text(json.dumps({"scene": "runtime", "version": v}))

    for v in ("v1", "v2"):
        (tmp_path / (v + ".md")).write_text(v)
    switch("v1")
    final = {"type": "final", "answer": "ok"}
    model = script(
        {"type": "tool_call", "name": "calculator", "arguments": {"expression": "1+1"}}, final
    )
    decide = model.decide

    def change(messages, schemas):
        switch("v2")
        return decide(messages, schemas)

    model.decide = change
    turn = run_turn("q", SCOPE, model, build_registry(None), prompt_dir=tmp_path)
    assert turn.version == "v1" and model.requests[1][0][0]["content"] == "v1"
    for v in ["v2", "v1"]:
        assert (
            run_turn("q", SCOPE, script(final), build_registry(None), prompt_dir=tmp_path).version
            == v
        )
        switch("v1")
