import httpx

from app.agent.model import ModelError
from app.agent.runtime import encode
from app.core.settings import Settings


class Live:
    """通过兼容 Chat Completions 的文本接口获取一次 JSON 决策。"""

    def __init__(self, settings: Settings, client: httpx.Client):
        self.settings, self.client = settings, client
        try:
            url = httpx.URL(settings.base_url)
            if (
                not url.host
                or url.userinfo
                or url.query
                or url.fragment
                or not (
                    url.scheme == "https"
                    or url.scheme == "http"
                    and url.host in ("localhost", "127.0.0.1", "::1")
                )
            ):
                raise ValueError
        except (httpx.InvalidURL, ValueError):
            raise ValueError("MODEL_BASE_URL 应为 HTTPS 服务根地址或本机 HTTP 地址") from None

    def decide(self, messages, schemas):
        system = messages[0]["content"] + "\n本轮可用工具 JSON Schema：" + encode(schemas)
        payload = {
            "model": self.settings.name,
            "stream": False,
            "messages": [{"role": "system", "content": system}, *messages[1:]],
        }
        if len(encode(payload)) > 32000:
            raise ModelError("CONTEXT_LIMIT")
        try:
            response = self.client.post(
                self.settings.base_url.rstrip("/") + "/chat/completions",
                headers={"Authorization": "Bearer " + self.settings.key},
                json=payload,
                timeout=30,
                follow_redirects=False,
            )
            if response.status_code in (401, 403):
                raise ModelError("AUTH_ERROR")
            if response.status_code == 429:
                raise ModelError("RATE_LIMIT")
            response.raise_for_status()
            text = response.json()["choices"][0]["message"]["content"]
            if not isinstance(text, str) or len(text) > 16000:
                raise ValueError
            return text
        except httpx.TimeoutException:
            raise ModelError("TIMEOUT") from None
        except (httpx.HTTPError, httpx.InvalidURL):
            raise ModelError("HTTP_ERROR") from None
        except (KeyError, IndexError, TypeError, ValueError, RecursionError):
            raise ModelError("BAD_RESPONSE") from None
