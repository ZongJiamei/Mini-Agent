from typing import Literal

from pydantic import Field

from app.tools.calculator import Expression, calculate
from app.tools.mcp_client import remote
from app.tools.registry import Args, Tool, ToolRegistry
from app.tools.todo import Todo, todo_handler


class Search(Args):
    query: str = Field(min_length=1, max_length=150)


class Weather(Args):
    city: str = Field(min_length=1, max_length=64)
    day: Literal["今天", "明天", "后天"]


def build_registry(db):
    registry = ToolRegistry()
    registry.register(
        Tool("calculator", "十进制四则运算，使用 + - * / 和括号", Expression, calculate)
    )
    registry.register(
        Tool("search", "通过 MCP 联网搜索网页，返回标题、摘要和原始链接", Search, remote("search"))
    )
    registry.register(
        Tool("weather", "通过 MCP 查询城市天气，日期按当地时间", Weather, remote("weather"))
    )
    registry.register(
        Tool(
            "todo",
            "管理本会话待办。add 必填 text，done 必填 id，list 仅传 action",
            Todo,
            todo_handler(db),
        )
    )
    return registry
