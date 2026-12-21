from typing import Protocol


class ModelError(Exception):
    """模型适配器只抛出公开错误码。"""


class Model(Protocol):
    def decide(self, messages: list[dict], schemas: list[dict]) -> str: ...
