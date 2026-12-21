"""本地 stdio MCP 服务。只开放两个固定的数据源。"""

from typing import Literal

import httpx
from mcp.server.fastmcp import FastMCP

from app.tools.providers import forecast, search_web

server = FastMCP("mini-agent-data", log_level="ERROR")


@server.tool()
def search(query: str) -> dict:
    """联网检索网页，返回标题、摘要和来源链接。"""
    with httpx.Client(timeout=10) as client:
        return search_web(query, client)


@server.tool()
def weather(city: str, day: Literal["今天", "明天", "后天"]) -> dict:
    """查询城市当地天气和预报。"""
    with httpx.Client(timeout=10) as client:
        return forecast(city, day, client)


if __name__ == "__main__":
    server.run(transport="stdio")
