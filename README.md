# Mini-Agent

一个用 Python 3.12 写的最小可用 Agent。模型负责判断是否需要工具，程序负责校验参数、执行工具、把结果交回模型。主循环在 [app/agent/runtime.py](app/agent/runtime.py)，没有引入 Agent 框架。

## 运行演示

输入「算一下 18×7，再把结果记到待办」。展开调用记录，可以看到计算器返回的 `126` 是怎么写进待办的。接着新建对话查杭州天气，再切回原对话，看看两边的待办清单有什么不同。

[查看演示视频（MP4，37 秒）](docs/media/mini-agent.mp4) · [下载视频](https://github.com/ZongJiamei/Mini-Agent/raw/refs/heads/main/docs/media/mini-agent.mp4)

视频带中文字幕，剪短了等待模型响应的片段。下面是两倍速预览。

[![Mini-Agent 运行演示，先计算并记待办，再切换对话查天气，最后勾选待办并刷新页面](docs/media/preview.gif)](docs/media/mini-agent.mp4)

<details>
<summary>展开查看 3 张运行截图</summary>

**一次提问，连续调用两个工具**

计算器返回 `126` 后，待办工具收到的内容是 `18×7=126`。写入成功后返回了待办编号 `1`，右侧清单里也能看到这条记录。

![计算器与待办工具的调用参数、返回值和右侧待办清单](docs/media/tool-calls.png)

**新对话有自己的待办清单**

新建对话，问「杭州明天天气怎么样？需要带伞吗？」回复里能看到 Open-Meteo 的预报来源，右侧清单为空。

![杭州天气预报和新对话的空待办清单](docs/media/weather-session.png)

**刷新后保留完成状态**

切回第一段对话，勾选刚才的待办。刷新页面再打开清单，`18×7=126` 仍然显示为已完成。

![刷新页面后仍处于勾选状态的待办](docs/media/completed-todo.png)

</details>

## 本地安装

在仓库根目录执行，先确认 Python 是 3.12。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Linux 和 macOS 下把解释器路径换成 `.venv/bin/python`。

## 配置模型

第一次运行时，把 [.env.example](.env.example) 复制为项目根目录的 `.env.local`。只在本机填写，不要把密钥写进源码、命令历史或 README。已有配置时不用重新复制。

| 变量 | 用途 |
| --- | --- |
| MODEL_NAME | 模型名称，实测使用 agnes-3.0-flash |
| MODEL_BASE_URL | 兼容 Chat Completions 的服务根地址，按服务要求包含版本路径，程序追加 /chat/completions |
| MODEL_API_KEY | 当前服务的访问凭据 |
| MAX_STEPS | 每条输入的模型请求次数上限，默认 6，可配置 1 到 50 |

本地文件使用 KEY=value 格式，不需要引号。也可以通过环境变量一起注入前三项。进程中存在任意一个模型字段时，只用进程里的三个模型字段，避免把本地密钥发往其它服务。

## 启动网页

```powershell
.\.venv\Scripts\python.exe -m app.web
```

打开 [http://127.0.0.1:8765/](http://127.0.0.1:8765/)。不用额外启动前端构建服务。端口被占用时可加 `--port 8766`。如果只想看界面，可以先不填密钥。实际发消息需要模型配置。

1. 在第一个标签页输入「查一下杭州明天的天气，再把出门带伞记到待办」。
2. 从首页地址另开一个标签页，输入「本周做了登录和单测，帮我写两句周报，再把周五发周报记到待办」。
3. 回到第一个标签页，先问「刚才查的是哪座城市」，再问「那今天呢」。展开工具记录，对比两次的城市和日期。
4. 分别打开两个窗口的待办清单。完成带伞以后，刷新页面，确认周五发周报仍是未完成。

每次新建对话生成一个独立编号，发送后保存在网址的 # 后面。打开带编号的链接表示恢复同一个会话。网页只监听本机，使用单人工作区，用户编号用于数据分区，未提供登录鉴权。

## 命令行

```powershell
.\.venv\Scripts\python.exe -m app.cli --user A --session w1 --trace
```

另开终端把 w1 换成 w2。同一个工作目录默认共用 `data/agent.sqlite3`。输入 `/history` 看历史，`/sessions` 列出会话，`/exit` 退出。用相同的 user 和 session 重新启动即可接着聊。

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

## Memory 的召回和放置

1. **收到新输入时**，按用户和窗口查询 SQLite 中的摘要、摘要覆盖位置和后续完整轮次。一次输入只加载一次历史。
2. **请求模型时**，依次放入系统提示词和工具 Schema、历史摘要、最近对话、当前输入、本轮调用与结果。工具用 call_id 关联。调用后只追加新事件。日志不进上下文，待办状态重新查询。
3. **超出预算时**，按完整轮次从旧到新压缩。默认最多 8 轮，摘要和近期历史合计 6000 字符，摘要最多 800 字符。保留早期约束和较新的结论，摘要与覆盖位置在同一事务更新。字符预算是近似值，中间细节可能丢失，原始轮次仍保存在本地。
4. **本轮结束时**，写入用户输入、工具事件、最终答复和状态。单次用户输入最多 4000 字符，过长的工具结果给模型传预览。

本地数据库保存明文历史。模型服务会收到所需上下文，联网搜索会发送查询词，天气服务会收到地点信息。请勿输入敏感数据。

## 测试和开发记录

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.verify_live
```

第一条跑离线回归。第二条使用真实模型和临时数据库，会消耗模型用量。批量验收对模型请求做了间隔控制，遇到 429 会停止。命令行加 `--trace` 可查看 run_id、step、工具名、耗时和错误码。

[开发提示词](prompt.md) · [运行时模板](prompts/runtime/v3.md) · [版本记录](CHANGELOG.md)

[测试用例](docs/acceptance.md) · [验收结果](docs/runs.md) · [问题记录](docs/issues.md)
