from threading import Thread
from uuid import uuid4

import httpx
import pytest

from app.core.settings import Settings
from app.web import create_server


@pytest.fixture
def site(tmp_path):
    path = tmp_path / "web.db"
    settings = Settings(6, "unit-test", "https://example.invalid", "TEST_ONLY_MARKER")
    with create_server(path, settings, 0) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with httpx.Client(
                base_url=f"http://127.0.0.1:{server.server_port}",
                headers={"X-Mini-Agent": "web"},
                trust_env=False,
            ) as client:
                yield client, path
        finally:
            server.shutdown()
            thread.join()


def test_private_files_and_origin(site):
    client, _ = site
    for path in ("/", "/style.css", "/app.js", "/mark.svg"):
        response = client.get(path)
        assert response.status_code == 200 and "TEST_ONLY_MARKER" not in response.text
    for path in ("/.env.local", "/app/web.py", "/data/agent.sqlite3"):
        assert client.get(path).status_code == 404
    response = client.post("/api", json={"action": "list"})
    assert response.json() == {"model": "unit-test", "sessions": []}
    for extra in [
        {"Origin": "https://example.invalid"},
        {"Host": "example.invalid"},
        {"X-Mini-Agent": ""},
    ]:
        assert client.post("/api", json={"action": "list"}, headers=extra).status_code == 403


def test_web_sessions(site, monkeypatch, script):
    client, _ = site
    first, second = uuid4().hex, uuid4().hex
    requests = []

    def model(*args):
        fake = script(
            {
                "type": "tool_call",
                "name": "todo",
                "arguments": {"action": "add", "text": "测试条目"},
            },
            {"type": "final", "answer": "已记录"},
        )
        requests.append(fake)
        return fake

    monkeypatch.setattr("app.web.Live", model)

    def post(action, session, **data):
        return client.post("/api", json=dict(action=action, session=session, **data))

    assert post("send", first, text=" ").status_code == 400
    result = post("send", first, text="创建测试条目").json()
    item = result["todos"][0]["id"]
    assert post("view", first).json() == result
    assert post("rename", first, text="今天").json()["title"] == "今天"
    assert post("send", second, text="另一个窗口").status_code == 200
    assert "创建测试条目" not in str(requests[1].requests)
    assert post("done", second, id=item).status_code == 400
    assert post("done", first, id=item).json()["todos"][0]["done"]
    assert not post("view", second).json()["todos"][0]["done"]
    assert len(post("list", first).json()["sessions"]) == 2
    assert post("view", "not-a-session").status_code == 400
