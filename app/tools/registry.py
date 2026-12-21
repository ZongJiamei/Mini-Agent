from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, ValidationError

from app.db.store import Scope


class Args(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    params: type[Args]
    handler: Callable


def result(data: Any = None, code: str = "", message: str = "") -> dict:
    return {"ok": not code, "data": data, "error_code": code, "message": message}


class ToolError(Exception):
    pass


class ToolRegistry:
    def __init__(self):
        self.tools: dict[str, Tool] = {}

    def register(self, tool: Tool):
        if tool.name in self.tools:
            raise ValueError("重复注册")
        self.tools[tool.name] = tool

    def list_schemas(self):
        return [
            {
                "name": t.name,
                "description": t.description,
                "parameters": t.params.model_json_schema(),
            }
            for t in self.tools.values()
        ]

    def execute(self, name: str, arguments: dict, scope: Scope, call_id: str) -> dict:
        tool = self.tools.get(name)
        if tool is None:
            return result(None, "UNKNOWN_TOOL", "工具未注册")
        try:
            params = tool.params.model_validate(arguments)
        except ValidationError:
            return result(None, "BAD_ARGUMENTS", "请按工具 Schema 检查参数")
        try:
            return result(tool.handler(params, scope, call_id))
        except ToolError as exc:
            return result(None, "TOOL_ERROR", str(exc))
        except Exception:
            return result(None, "TOOL_EXCEPTION", "工具执行异常，请检查状态")
