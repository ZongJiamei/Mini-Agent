import asyncio
import json
import os
import sys
from pathlib import Path

from app.tools.registry import ToolError


async def request(name, arguments):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.tools.mcp_server"],
        cwd=Path(__file__).resolve().parents[2],
        env={"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"},
    )
    with open(os.devnull, "w") as errlog:
        async with asyncio.timeout(40), stdio_client(server, errlog=errlog) as streams:
            async with ClientSession(*streams) as session:
                await session.initialize()
                names = {t.name for t in (await session.list_tools()).tools}
                if name not in names:
                    raise ValueError("unknown MCP tool")
                reply = await session.call_tool(name, arguments)
    if reply.isError:
        raise ToolError("外部服务暂不可用，请稍后重试")
    data = reply.structuredContent
    if data is None and len(reply.content) == 1 and reply.content[0].type == "text":
        data = json.loads(reply.content[0].text)
    if not isinstance(data, dict):
        raise ToolError("MCP 返回格式异常")
    if "error" in data:
        raise ToolError(data["error"])
    return data


def remote(name):
    def execute(args, scope, call_id):
        try:
            return asyncio.run(request(name, args.model_dump()))
        except ToolError:
            raise
        except Exception:
            raise ToolError("MCP 数据源连接失败，请检查网络或稍后重试") from None

    return execute
