# Among Agents · 星环号

Windows x64 桌面观战游戏。你担任导演，成员自行移动、做任务、击杀、报告、发言和投票。

## 第一次启航

1. 完整解压 AmongAgents-Windows-x64.zip，双击 AmongAgents 文件夹中的 AmongAgents.exe。保留旁边的 _internal、assets、maps 和 skins。
2. 进入「开始新游戏」，默认 8 人、2 狼、每人 4 个任务。直接点「启航」可看离线演示，费用为零。初次启动即使本机有密钥，默认成员仍使用 Mock。
3. 房间里的金色感叹号表示任务点，红色按钮是紧急会议台。点击成员可查看剩余任务、目标、怀疑、工具结果和私有记忆。点击「切换个人视野」查看实际视距和墙体遮挡。右侧面板可滚动。
4. 空格暂停或继续。顶栏切换 0.25–8 倍速、重开或终止。滚轮缩放，拖动空地平移，F11 全屏。Esc 关闭详情或暂停。全局设置可以隐藏名牌、任务标记和关闭音效。
5. 「历史对局」可打开结算、投票、关键事件和所有事件。对局不提供中途读档或动画回放。

## 真实模型

打开成员卡，在「模型连接」切换服务商，核对 Base URL 与模型 ID，输入 API Key 或使用下表中的环境变量。点击输入框后可直接覆盖原内容，Ctrl + V 粘贴。点击「测试连接」会实际发出一次短请求。点击「完成编辑」保存当前密钥，再到大厅保存预设。自动读取的环境变量需在启动游戏前设置。

「全员使用此模型」只同步模型参数，保留各自的皮肤、头像、职业、人格和密钥绑定。使用同一家官方服务时，环境变量可供多名成员共用。不同服务可混用。连接测试和真实对局都可能计费，测试不计入单局额度。建议初次真实试玩先减少人数、任务和预算。正式对局不会在模型异常时改用 Mock。

| 服务商 | 默认模型示例 | 环境变量 |
| --- | --- | --- |
| DeepSeek | deepseek-flash | DEEPSEEK_API_KEY |
| GPT | gpt-4.1-mini | OPENAI_API_KEY |
| Claude | claude-sonnet-4-6 | ANTHROPIC_API_KEY |
| Qwen | qwen-plus | DASHSCOPE_API_KEY |
| Grok | grok-4-fast-non-reasoning | XAI_API_KEY |
| GLM | glm-4.7 | ZHIPUAI_API_KEY |
| Doubao | doubao-seed-1-6-251015 | ARK_API_KEY |
| Gemini | gemini-2.5-flash | GEMINI_API_KEY |
| Kimi | kimi-k2.5 | MOONSHOT_API_KEY |

这些是程序内的可编辑初值。不同账号、地域和工作空间可用的模型及地址不同。豆包可填已开通的推理接入点 ID，百炼可换成自己的工作空间地址。新地址需要在成员卡单独配置密钥。Claude 使用 Messages 协议。其余服务使用 Chat Completions 或其变体。选择「兼容 API」可自定服务或连接本机模型。Base URL 写到版本号即可，程序追加 /messages 或 /chat/completions。远程地址使用 HTTPS，本地回环地址也支持 HTTP。Temperature 设为 -1 会省略该字段。思考型模型若输出截断，可提高最大输出和超时，或改为兼容的非思考模型。

原生人格不附加倾向。同人预设文字可编辑，也可以切换自定义。模型只能看到个人感知、目标、已知事实及当前可选行动。导演能看到更多信息。模型返回的简短依据保存在个人详情中。

## 对局规则与数据

- 当前飞船支持 3–12 名成员。通过添加、复制、删除成员调整人数。默认平民和狼人身份随机，也可指定。狼人数必须少于成员的一半。
- 平民在全部狼人出局或存活平民的有效任务全部完成时获胜。出局者不再承担任务。狼人伪装任务不计入总进度。存活狼人数达到或超过存活平民数时狼人获胜。
- 狼人开局有最多 5 秒保护冷却，会议后至少 4 秒。紧急会议需靠近会议台，每人有独立次数。发现视野内遗体可直接报告。开会清除遗体并中断未完成的操作。发言按席位顺序进行。存活成员独立投票，可投自己或弃票。并列或弃票领先时无人出局，「过半」还要求得票超过全部存活者的一半。
- 请求异步执行，速度按钮只改变模拟时钟。配置中的决策间隔按模拟秒，超时按实际秒。重要观察可提前触发决策。暂停、离场及阶段切换使旧请求失效。断网、限流和非法输出有有限重试，连续失败会暂停。达到预算时中止并保留记录，不虚构获胜方。
- 请求前按 UTF-8 字节、固定开销及最大输出预留预算。有用量回执后按输入输出更新。失效请求或缺少回执时保留预留量。结算列显示收到的用量，无法代表供应商最终账单。已发出的请求可能在本地取消后继续计费。
- 游戏配置里有 A–D 四个存档位，也可导入导出 JSON。保存预设或成功启航后，下次启动读取上次配置。configs/demo.json 是不含凭据的默认示例。
- 「全局设置 → 打开本地数据目录」进入 %LOCALAPPDATA%\AmongAgents。voyages.db 是 SQLite 对局库，包含人格、公开发言、行动和导演视角的私有事件。分享数据库前注意隐私。keys 下的密钥由 Windows DPAPI 加密，按成员名、服务商和地址区分。改名或切换地址后需重新绑定。不要在名称、Prompt、模型名或 URL 内填密钥。导入第三方配置后先检查服务地址。
- 如遇 HTTP 401，核对密钥与服务地域。404 请核对模型和路径。429 可降低并发。上下文预算太小时，可先提高到 6000 以上。如果出现启动异常，请检查发行目录完整性及本地数据目录的 startup.log。

## 源码与构建

使用 Windows x64 和 Python 3.12，在源码根目录运行以下 PowerShell 命令。发行包用户无需这些步骤。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe build.py
```

构建前请关闭旧版游戏。build.py 会重新生成 release/AmongAgents，运行单元及集成测试、常规窗口启动测试和离线整局测试，最后生成 release/AmongAgents-Windows-x64.zip。构建验收截图与结果位于 build/verification。自定义地图和皮肤应先放在源码对应目录内，避免重建覆盖。

程序使用 pygame-ce / SDL2，Python 规则层和后台异步 Agent 线程打包在同一个 Windows 进程中。Godot 下载未正常完成，采用统一 Python 运行时使桌面端和测试共用同一套模拟代码。没有额外的浏览器、本地端口或需要手动关闭的后端。

工程说明见 [模块边界](docs/architecture.md)、[扩展方法](docs/extensions.md)、[测试记录](docs/verification.md) 及 [资源来源](NOTICE.md)。
