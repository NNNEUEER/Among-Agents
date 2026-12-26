# 扩展指南

## 地图

在 maps 下复制 orbit 为新的目录，修改 map.json 及同目录图片，重启即可从规则页选择。目录名是存档中的 deck ID。保留默认 orbit 供初始配置和演示使用。坐标原点在左上角，向右和向下为正。角色碰撞点是脚底中心。

| 字段 | 用途 |
| --- | --- |
| name、image、size | 显示名称、底图相对路径、原始宽高 |
| console、radius | 会议台位置、交互半径 |
| spawns | 按席位排列的出生点，数量决定地图人数上限，程序最多 12 人 |
| rooms | 房间数组。name 在地图内唯一，center 用于导航，label 可指定文字位置 |
| rooms[].floor | 可行走矩形列表，每个矩形为 [左, 上, 右, 下] |
| rooms[].task | 可选任务，包含 name、at 坐标和 seconds 时长。每个房间至多一个任务 |
| passages | 与房间地面相交的走廊矩形。地面及走廊的并集之外均为阻挡区域 |
| gates | 可选竖向舱门装饰 [横坐标, 上沿, 下沿]，实际通行依赖 passages |

用多块矩形围出障碍，通道端部要有重叠。所有出生点、任务点和房间中心都要从会议台可达。Deck 在重叠中心建立通道点，沿完整可行走线段连边，以最短路规划移动，同一几何判定用于目击、击杀和报告。新增地图后同时检查人数、任务数、门洞宽度和视线。地图配置有误时可暂时将该地图移出 maps 排查。

## 皮肤

在 skins 下添加独立文件夹，目录名作为皮肤 ID，包含 UTF-8 的 skin.json 和贴图。下列形式可以直接加载透明 PNG，四张图的脚底宜在同一基线。头像取正面上部，地图按移动方向选择贴图。成员卡允许将另一套皮肤选为头像。

```json
{"name":"Nova","front":"front.png","back":"back.png","left":"left.png","right":"right.png"}
```

横排三视图从左到右依次为正面、朝左的侧面和背面。朝右时游戏会镜像侧面。用 `sheet` 指定图片，`cuts` 依次表示正侧分界、侧背分界、上边界、下边界，单位为图片像素。

- 透明 PNG 可参考 [Grok](../skins/Grok/skin.json) 和 [豆包](../skins/Doubao/skin.json)，直接使用图片的透明通道。
- 白底三视图可参考 [GPT](../skins/GPT/skin.json)。设定 `"material": "paper"` 后，游戏会将与边界连通的白色背景设为透明。

旧版共用九宫格图集仍可通过 `atlas` 编号加载。皮肤与人格、职业、驱动模型互不绑定。

## 职业与技能

1. 在 game/roles.py 继承 Ability，给出唯一工具名 name、合法阶段 phase、targets(world, player) 和 execute(world, player, target)。无目标返回 [""]，不可用返回空列表。目标应来自该角色的合法感知。需要冷却时在 Player 中添加状态，由 World.step 推进。调用 world.emit 指定 private、local、public 或默认 global。
2. 继承 Role 或 Crewmate，定义 name、faction，组合 components。将类加入 ROLES，角色卡即可指定。当前随机池只分配基础平民、狼人。需要新随机分配比例时在 World 初始化和配置校验中加入对应名额。
3. 新阵营使用 Faction。独立胜利条件继承 WinCondition，evaluate 返回 (胜方, 原因) 或 None，按优先级加入 CONDITIONS。复查原有平民和狼人的胜利判定对新阵营的适用范围。现有技能清单由 World.tools 动态计算，World.apply 再次校验。
4. 如要传递额外信息，在 World.snapshot 逐项加入该角色可以知道的字段。禁止将世界对象、全局事件、凭据或未公开的票型传给模型。新规则需要补齐权限、失效请求、目击和胜利测试，再重新构建 EXE。

## 模型

兼容 Chat Completions 的服务可直接在界面选择「兼容 API」。需要固定预设时，在 game/config.py 的 MODELS 添加显示名称、默认 Base URL、模型名和环境变量名，在 agent/models.py 的 ADAPTERS 注册 Chat 或其子类。其他协议可实现 Model.complete，返回 Answer。Claude 类演示了不同的请求头、请求体和回执解析。

决策统一为单个 JSON 对象，字段为 tool、target 和可选的 reason、suspect 字符串。speak 的 target 是发言文本。其他 target 必须是本次 tools 中对应的选项。解析后还须通过世界端的实时校验。供应商原始错误体和请求头不得写入日志。先在 tests/test_models.py 的本地端点验证，再用已获授权的模型做小额联调。
