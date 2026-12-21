# Mini-Agent

一个用 Python 3.12 写的最小可用 Agent。模型负责判断是否需要工具，程序负责校验参数、执行工具、把结果交回模型。主循环在 [app/agent/runtime.py](app/agent/runtime.py)，没有引入 Agent 框架。

## 本地安装

在仓库根目录执行，先确认 Python 是 3.12。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Linux 和 macOS 下把解释器路径换成 `.venv/bin/python`。

## 工具注册

在 [catalog.py](app/tools/catalog.py) 注册名称、描述、参数模型和执行函数。注册中心用同一个 Pydantic 模型导出 JSON Schema 和校验参数。工具返回 ok、data、error_code 和 message。

| 工具 | 参数 | 实现 |
| --- | --- | --- |
| calculator | expression | Decimal 四则运算和括号，限制表达式长度、AST 节点和数值范围 |
| search | query | MCP 调用 Bing RSS，最多返回 3 条网页标题、摘要和来源 |
| weather | city、day | MCP 先查询城市坐标，再取当地今天、明天或后天的温度、天气和降水概率 |
| todo | action，按需传 text 或 id | SQLite 新增、列出、完成待办，模型不能指定用户和窗口 |

两个网络工具使用 [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)。客户端按需启动 [stdio 服务](app/tools/mcp_server.py)，完成握手、发现和调用。天气数据来自 [Open-Meteo](https://open-meteo.com/)，城市通过 [Geocoding API](https://open-meteo.com/en/docs/geocoding-api) 解析。同名地点默认取第一个匹配，请核对返回的地区。搜索和天气依赖网络，服务不可达时返回错误。

## Agent 循环

```mermaid
flowchart TD
  A[用户输入] --> B[加载本轮模板、历史和工具定义]
  B --> C[调用模型]
  C --> D{解析一个 JSON 动作}
  D -->|final| E[保存并返回回答]
  D -->|tool_call| F[校验名称和参数]
  F --> G[执行工具并追加调用和结果]
  G --> C
  D -->|首次格式错误| C
  D -->|连续格式错误或到达上限| H[保存失败状态和已完成操作]
```

解析器区分 tool_call 和 final，提取可选的公开操作说明 reason_summary。内部推理不放入上下文。一次模型请求只处理一个动作，纠正格式也占用一步。最后一步只允许结束。未知工具、参数错误和工具异常会返回到模型，模型超时或限流会结束本轮。写操作成功后立即保存回执，同一个 call_id 再执行不会重复写入。新请求有新的 call_id，失败后重试前先核对待办。
