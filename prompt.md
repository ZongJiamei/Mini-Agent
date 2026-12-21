# Mini-Agent 开发记录

## 开发提示词的共同约束

```text
你正在独立仓库 mini-agent 中开发一个最小可用 Agent。先读 README、prompt.md、当前相关代码和测试，检查 git status。首次初始化时允许文件不存在。先简述现状、改动范围和验收方式，再直接完成本次任务。

1. 使用 Python 3.12。自行实现 Runtime、工具注册、决策解析、会话与上下文管理。禁止使用现成 Agent 框架、托管 Agent 循环或自动工具执行器。禁止按用户关键词硬编码工具选择。
2. 本次只实现当前 P 编号要求。沿用已有模块边界和命名，保留用户未提交的改动，不做无关重构。无需前端、RAG、Redis、Docker。
3. 模型凭据只读环境变量。不读取、打印或提交真实密钥和本地环境文件。测试默认离线，真实模型验证需显式开启。不得在日志或报告里写完整对话、请求头、模型原始响应或私有推理。
4. 为新增行为编写可重复的 pytest 测试，涉及修复时先写失败用例。实际运行相关测试及已有回归测试。测试无法执行时写明原因。
5. 交付时列出改动文件、关键选择、运行命令、实测结果、剩余限制及建议的中文 Git 提交信息。每个阶段独立提交，验收通过后再创建版本标签。
```

## P00 · 初始化 CLI、配置和离线测试

**开发提示词**

```text
按 core、agent、schemas、tools、services、db 分层初始化 mini-agent。保持最小骨架，有实现时再创建具体模块。

1. 检查 .venv，补齐 requirements.txt、.gitignore、.env.example 和 README 快速启动。使用 Pydantic v2、pytest 和轻量 HTTP 客户端，SQLite 使用标准库。
2. 用 app/core/settings.py 统一读取 MODEL_NAME、MODEL_BASE_URL、MODEL_API_KEY、MAX_STEPS。前三项在空模板中留空，默认 MAX_STEPS=6。离线模式可无密钥，真实模式缺配置时报中文错误且不泄漏配置值。
3. app/cli.py 提供 --help，约定 --user、--session、--mode，后续阶段再接通对话。忽略虚拟环境、真实环境文件、缓存、日志、SQLite 数据及旁文件。确认 .env.example 可被跟踪。
4. 验收 python -m app.cli --help 和 python -m pytest -q。至少覆盖离线配置、非法步数和真实模式缺少配置。不要创建真实密钥。
```

**设计与验证**

我先用 Python 3.12 建立独立环境，把配置校验放在 CLI 启动时。这样没有密钥也能开发和运行测试。TC-01 检查缺少凭据时的报错。

`python -m pytest -q` · `5 passed in 0.04s`

## P01 · 实现模型决策协议与模板加载

**开发提示词**

```text
请在 app/schemas 和 app/agent 中实现模型接口、输出解析器与按顺序返回预设响应的测试替身。真实 HTTP 留到 P06。

1. 统一模型接口接收 messages 和动态工具定义，返回待解析文本。测试替身需记录每次请求的独立快照，避免后续修改污染断言。
2. 用 Pydantic 判别联合严格解析以下两种 JSON，每次恰好一个动作。reason_summary 是可选的公开决策摘要，限制为 100 字。不要要求模型输出内部思维链。
{"type":"tool_call","name":"calculator","arguments":{"expression":"18*7"},"reason_summary":"先获得准确乘积"}
{"type":"final","answer":"计算结果是 126。"}
3. 拒绝非法 JSON、未知动作、混合动作、空答案、缺字段及非对象 arguments，返回统一错误码。解析器只校验结构，工具是否存在和具体参数交给注册中心。
4. 新建 prompts/runtime/v1.md 和 active.json，按下方运行时模板样例编写。加载器根据场景和版本选择文件，缺失或版本非法时明确失败。
5. 写 tests/test_parser.py，覆盖正常与异常分支。确保错误处理没有执行任何工具。
```

**设计与验证**

我把动作分成工具请求和最终回答两类，解析器只负责结构校验。测试替身保留每次请求的快照，后续可以检查模型在每一步究竟收到了什么。对应 TC-02。

`python -m pytest -q` · `14 passed in 0.24s`
